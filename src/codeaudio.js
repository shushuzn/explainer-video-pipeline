/* CodeAudio decoder: turns <audio xmlns="urn:audio-mdct"> into PCM samples. */
(function () {
  "use strict";
  const AUDIO_NS = "urn:audio-mdct";
  const HOPS = new Set([120, 128, 160, 192, 256, 384, 512, 576, 768, 1024, 1152, 1536]);
  const rendererCache = new Map();

  function integer(value, min, max) {
    const n = Number(value);
    if (value === null || !/^-?(?:0|[1-9]\d*)$/.test(value) ||
        !Number.isSafeInteger(n) || n < min || n > max) {
      throw new Error("CodeAudio integer parameter out of range");
    }
    return n;
  }

  function makeFrameParser(rate, hop, frameCount) {
    return function frame(value) {
      if (!/^(?:0|[1-9]\d*)(?:\.\d{1,7})?s$/.test(value || "")) {
        throw new Error("Invalid CodeAudio timestamp");
      }
      const [whole, fraction = ""] = value.slice(0, -1).split(".");
      const divisor = 10n ** BigInt(fraction.length);
      const numerator = (BigInt(whole) * divisor + BigInt(fraction || "0")) * BigInt(rate);
      const step = divisor * BigInt(hop);
      const result = numerator / step;
      if (numerator % step || result >= BigInt(frameCount)) {
        throw new Error("CodeAudio timestamp outside its hop grid");
      }
      return Number(result);
    };
  }

  function parseTrack(track) {
    if (!track || track.namespaceURI !== AUDIO_NS || track.localName !== "audio") {
      throw new Error("Expected a CodeAudio track");
    }
    const rate = integer(track.getAttribute("rate"), 16000, 24000);
    const length = integer(track.getAttribute("samples"), 1, 1_440_000);
    const seconds = track.getAttribute("duration") || "";
    const profile = track.getAttribute("profile") || "";
    const profileMatch = /^mdct-r(?:16000|24000)-h(\d+)-q(\d+)-legacybg$/.exec(profile);
    const hop = Number(profileMatch?.[1]);
    const qmax = Number(profileMatch?.[2]);
    const noiseGain = Number(track.getAttribute("noiseGain"));
    const peakLimit = Number(track.getAttribute("peak"));
    if (![16000, 24000].includes(rate) || !HOPS.has(hop) ||
        !Number.isInteger(qmax) || qmax < 9 || qmax > 255 ||
        !profile.startsWith(`mdct-r${rate}-`) ||
        !/^(?:0|[1-9]\d*)(?:\.\d+)?s$/.test(seconds) ||
        Math.abs(parseFloat(seconds) * rate - length) > 0.002 ||
        !track.hasAttribute("noiseGain") || !Number.isFinite(noiseGain) ||
        noiseGain < 0 || noiseGain > 2 ||
        !track.hasAttribute("peak") || ![0, 0.99].includes(peakLimit)) {
      throw new Error("Unsupported CodeAudio profile");
    }
    const frameCount = Math.ceil(length / hop) + 1;
    const bins = new Int32Array(frameCount * hop);
    const gains = new Int32Array(frameCount);
    const main = track.children[0];
    const background = track.children[1];
    const isLayer = (node, id) =>
      node?.namespaceURI === AUDIO_NS && node.localName === "g" && node.id === id;
    if (track.children.length !== 2 ||
        !isLayer(main, "mdct-main") || !isLayer(background, "stochastic-background")) {
      throw new Error("Invalid CodeAudio layers");
    }
    const frame = makeFrameParser(rate, hop, frameCount);

    let priorStart = -1;
    let priorFrame = -1;
    const binEdges = [hop / 16, hop / 4, hop / 2, hop];
    let rowCount = 0;
    for (const segment of main.children) {
      const start = frame(segment.getAttribute("at"));
      const base = integer(segment.getAttribute("gainDb"), -200, 60);
      if (segment.localName !== "g" || segment.namespaceURI !== AUDIO_NS ||
          start % 16 || start <= priorStart) {
        throw new Error("Invalid CodeAudio segment");
      }
      priorStart = start;
      for (const row of segment.children) {
        const t = frame(row.getAttribute("at"));
        const gain = base + integer(row.getAttribute("gainOffsetDb"), -260, 260);
        if (row.localName !== "cosine" || row.namespaceURI !== AUDIO_NS ||
            t < start || t >= start + 16 || t <= priorFrame ||
            gain < -200 || gain > 60) {
          throw new Error("Invalid CodeAudio cosine row");
        }
        priorFrame = t;
        gains[t] = gain;
        rowCount += 1;
        let nextBin = 0;
        for (const chunk of (row.getAttribute("bins") || "").split(" ")) {
          if (!chunk) continue;
          if (!/^\d+:-?\d+(?:,-?\d+)*$/.test(chunk)) {
            throw new Error("Invalid CodeAudio bin run");
          }
          const [index, encoded] = chunk.split(":");
          const first = integer(index, nextBin, hop - 1);
          const values = encoded.split(",");
          nextBin = first + values.length;
          if (values.length > 16 ||
              nextBin > binEdges.find((edge) => edge > first)) {
            throw new Error("Invalid CodeAudio bin span");
          }
          values.forEach((value, offset) => {
            bins[t * hop + first + offset] = integer(value, -qmax, qmax);
          });
        }
      }
    }

    const hzEdges = [0, 150, 300, 500, 800, 1200, 1800, 2500, 3500, 4700, 6200, rate / 2]
      .map((hz) => Math.max(0, Math.min(hop, Math.ceil(hz * 2 * hop / rate - 0.5))));
    if (background.children.length !== hzEdges.length - 1) {
      throw new Error("CodeAudio band count differs from its profile");
    }
    const noise = [...background.children].map((band, index) => {
      if (band.localName !== "band" || band.namespaceURI !== AUDIO_NS ||
          integer(band.getAttribute("lo"), 0, hop) !== hzEdges[index] ||
          integer(band.getAttribute("hi"), 0, hop) !== hzEdges[index + 1]) {
        throw new Error("Invalid CodeAudio band");
      }
      const knots = (band.getAttribute("knots") || "").split(" ").filter(Boolean).map((pair) => {
        const [at, gain, extra] = pair.split(":");
        if (extra !== undefined) throw new Error("Invalid CodeAudio band knot");
        return [frame(at), integer(gain ?? null, -120, 10)];
      });
      if (!knots.length || knots[0][0] !== 0 || knots.at(-1)[0] !== frameCount - 1 ||
          knots.some(([at], i) => i > 0 && at <= knots[i - 1][0])) {
        throw new Error("CodeAudio band knots do not span the track");
      }
      let k = 0;
      return Float64Array.from({ length: frameCount }, (_, t) => {
        while (k < knots.length - 2 && t > knots[k + 1][0]) k += 1;
        const [start, low] = knots[k];
        const [end, high] = knots[k + 1];
        return low + (high - low) * (t - start) / (end - start);
      });
    });
    return { rate, length, hop, qmax, frameCount, bins, gains, hzEdges, noise, noiseGain, peakLimit, rowCount };
  }

  function getRenderer(hop) {
    if (rendererCache.has(hop)) return rendererCache.get(hop);
    const width = 2 * hop;
    const windowArr = Float64Array.from({ length: width }, (_, j) =>
      Math.sin(Math.PI * (j + 0.5) / width));
    const bases = Array.from({ length: hop }, (_, k) => {
      const omega = Math.PI * (k + 0.5) / hop;
      const step = 2 * Math.cos(omega);
      let current = Math.cos(omega * (0.5 + hop / 2));
      let next = Math.cos(omega * (1.5 + hop / 2));
      return Float64Array.from(windowArr, (tap) => {
        const value = current * tap;
        const later = step * next - current;
        current = next;
        next = later;
        return value;
      });
    });
    const renderer = { width, window: windowArr, bases };
    rendererCache.set(hop, renderer);
    return renderer;
  }

  function synthesize(params) {
    const { rate, length, hop, qmax, frameCount, bins, gains, hzEdges, noise, noiseGain, peakLimit } = params;
    const renderer = getRenderer(hop);
    const bases = renderer.bases;
    const width = renderer.width;
    const mix = new Float32Array(length + 3 * hop);
    const amplitudes = new Float64Array(hop);
    let seed = 73421;
    for (let t = 0; t < frameCount; t += 1) {
      const offset = t * hop;
      const scale = Math.pow(10, gains[t] / 20);
      let any = false;
      for (let k = 0; k < hop; k += 1) {
        const q = bins[offset + k];
        if (q) {
          amplitudes[k] = Math.sign(q) * scale * Math.pow(Math.abs(q) / qmax, 2);
          any = true;
        } else {
          amplitudes[k] = 0;
        }
      }
      if (noiseGain > 0) {
        for (let b = 0; b < noise.length; b += 1) {
          const gain = noise[b][t];
          if (gain <= -100) continue;
          const amplitude = noiseGain * Math.pow(10, gain / 20) * Math.sqrt(3);
          for (let k = hzEdges[b]; k < hzEdges[b + 1]; k += 1) {
            if (bins[offset + k]) continue;
            seed ^= seed << 13;
            seed ^= seed >>> 17;
            seed ^= seed << 5;
            amplitudes[k] = amplitude * ((seed >>> 0) / 2147483648 - 1);
          }
        }
      }
      if (!any && noiseGain <= 0) continue;
      for (let k = 0; k < hop; k += 1) {
        const amplitude = amplitudes[k];
        if (!amplitude) continue;
        const basis = bases[k];
        for (let j = 0; j < width; j += 1) {
          mix[offset + j] += amplitude * basis[j];
        }
      }
    }
    const samples = mix.slice(hop, hop + length);
    let peak = 0;
    for (let i = 0; i < samples.length; i += 1) {
      const value = Math.abs(samples[i]);
      if (value > peak) peak = value;
    }
    if (!Number.isFinite(peak)) throw new Error("CodeAudio synthesis produced invalid samples");
    // Per-sample soft knee above peakLimit only: leave every below-threshold sample
    // bit-exact (a whole-track rescale would change level and destroy SNR).
    if (peakLimit) {
      const knee = 0.02;
      for (let i = 0; i < samples.length; i += 1) {
        const value = samples[i];
        const a = Math.abs(value);
        if (a > peakLimit) {
          samples[i] = Math.sign(value) * (peakLimit + knee * Math.tanh((a - peakLimit) / knee));
        }
      }
    }
    return { samples, rate, duration: length / rate };
  }

  function decodeTrack(track) {
    return synthesize(parseTrack(track));
  }

  function decodeTracks(tracks, onProgress) {
    let total = 0;
    let rate = 0;
    for (const track of tracks) {
      const params = parseTrack(track);
      total += params.length;
      rate = rate || params.rate;
      if (params.rate !== rate) throw new Error("CodeAudio tracks use different sample rates");
    }
    const out = new Float32Array(total);
    let offset = 0;
    tracks.forEach((track, index) => {
      const decoded = synthesize(parseTrack(track));
      out.set(decoded.samples, offset);
      offset += decoded.samples.length;
      if (onProgress) onProgress(index + 1, tracks.length);
    });
    return { samples: out, rate, duration: total / rate };
  }

  window.CodeAudio = { AUDIO_NS, parseTrack, synthesize, decodeTrack, decodeTracks };
})();