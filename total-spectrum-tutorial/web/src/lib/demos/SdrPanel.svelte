<!-- The Spectrum Lab: a live spectrum and waterfall from the demo band or
     the person's RTL-SDR (see spec.md, "Spectrum Lab"). preset sets the
     frequency it opens on; keyup shows the demo's "simulate my key-up". -->
<script>
	import { api } from '#lib/api.js';
	import { linePath } from '#lib/plot.js';
	import { formatHz, waterfallColor } from '#lib/rf.js';
	import { sdrPresets, binHz, peakBin, noiseFloor, tuning } from '#lib/sdr.js';
	import { servicesBetween } from '#lib/bands.js';

	let { preset = 162_475_000, keyup = false, title = 'Spectrum Lab' } = $props();

	let source = $state(/** @type {'demo'|'rtl'} */ ('demo'));
	// svelte-ignore state_referenced_locally
	let mhz = $state(preset / 1e6);
	let rate = $state(2_048_000);
	let autoGain = $state(true);
	let gainDb = $state(30);
	let status = $state(/** @type {any} */ (null));
	let frame = $state(/** @type {any} */ (null));
	let error = $state('');
	let polling = $state(false);
	let hover = $state(-1);
	/** @type {HTMLCanvasElement | undefined} */
	let canvas = $state();
	const W = 512;
	const H = 160;
	const lo = -100;
	const hi = -10;

	let peak = $derived(frame ? peakBin(frame.bins) : null);
	let floor = $derived(frame ? noiseFloor(frame.bins) : null);
	let shownCenter = $derived(frame?.settings.center_hz ?? Math.round(mhz * 1e6));
	let shownRate = $derived(frame?.settings.rate_hz ?? rate);
	let marks = $derived(servicesBetween(shownCenter - shownRate / 2, shownCenter + shownRate / 2));

	async function start() {
		error = '';
		try {
			status = await api('POST', '/api/sdr/start', tuning(source, mhz, rate, autoGain, gainDb));
			polling = true;
		} catch (e) {
			error = /** @type {Error} */ (e).message;
		}
	}

	async function stop() {
		polling = false;
		status = await api('POST', '/api/sdr/stop').catch(() => status);
	}

	function drawRow(/** @type {number[]} */ bins) {
		const ctx = canvas?.getContext('2d');
		if (!ctx || !canvas) return;
		ctx.drawImage(canvas, 0, 0, W, H - 1, 0, 1, W, H - 1); // scroll down one line
		const row = ctx.createImageData(W, 1);
		bins.forEach((t, i) => {
			const [r, g, b] = waterfallColor(t / 10, lo, hi);
			row.data.set([r, g, b, 255], i * 4);
		});
		ctx.putImageData(row, 0, 0);
	}

	$effect(() => {
		if (!polling) return;
		let alive = true;
		let after = 0;
		(async () => {
			while (alive) {
				try {
					const st = await api('GET', `/api/sdr/frame?after=${after}`);
					status = st;
					if (st.frame) {
						frame = st.frame;
						after = st.frame.seq;
						drawRow(st.frame.bins);
					}
					if (!st.running) {
						polling = false;
						if (st.error) error = st.error;
						return;
					}
				} catch (e) {
					error = /** @type {Error} */ (e).message;
					polling = false;
					return;
				}
				await new Promise((r) => setTimeout(r, 100));
			}
		})();
		return () => {
			alive = false; // leaving the page stops polling; the server lets the dongle go after 30 s
		};
	});

	function pointer(/** @type {PointerEvent} */ e) {
		const box = /** @type {SVGElement} */ (e.currentTarget).getBoundingClientRect();
		hover = Math.floor(((e.clientX - box.left) / box.width) * W);
	}
</script>

<div class="demo lab">
	<h3>{title}</h3>
	<div class="chips">
		<button aria-pressed={source === 'demo'} onclick={() => (source = 'demo')}>Demo band (no hardware)</button>
		<button aria-pressed={source === 'rtl'} onclick={() => (source = 'rtl')}>My RTL-SDR</button>
	</div>
	<div class="chips">
		{#each sdrPresets as p (p.label)}<button aria-pressed={Math.round(mhz * 1e6) === p.center_hz} onclick={() => { mhz = p.center_hz / 1e6; if (polling) start(); }}>{p.label}</button>{/each}
	</div>
	<div class="controls">
		<label>Centre frequency (MHz) <input type="number" min="24" max="1766" step="any" bind:value={mhz} onchange={() => polling && start()} /></label>
		<label>Width shown (sample rate)
			<select bind:value={rate} onchange={() => polling && start()}>
				{#each status?.rates ?? [1024000, 1400000, 1800000, 2048000, 2400000] as r (r)}<option value={r}>{(r / 1e6).toFixed(3)} MHz</option>{/each}
			</select>
		</label>
		{#if source === 'rtl'}
			<label class="inline"><input type="checkbox" bind:checked={autoGain} onchange={() => polling && start()} /> Automatic gain</label>
			{#if !autoGain}<label>Gain: {gainDb} dB <input type="range" min="0" max="49.6" step="0.1" bind:value={gainDb} onchange={() => polling && start()} /></label>{/if}
		{/if}
	</div>
	<div class="chips">
		{#if polling}<button class="quiet" onclick={stop}>Stop</button>{:else}<button onclick={start}>Start</button>{/if}
		{#if keyup && source === 'demo'}<button class="quiet" disabled={!polling} onclick={() => api('POST', '/api/sdr/keyup')}>Simulate my key-up on GMRS 1</button>{/if}
	</div>
	{#if error}<p class="error" role="alert">{error}</p>{/if}
	<svg class="plot" viewBox="0 0 {W} {H}" role="img" aria-label="Live spectrum" onpointermove={pointer} onpointerleave={() => (hover = -1)}>
		{#each [-20, -40, -60, -80] as db (db)}
			<line class="axis" x1="0" x2={W} y1={((hi - db) / (hi - lo)) * H} y2={((hi - db) / (hi - lo)) * H} />
			<text x="2" y={((hi - db) / (hi - lo)) * H - 2}>{db} dBFS</text>
		{/each}
		{#each marks as m (m.name)}
			{@const a = Math.max(0, ((m.lo - (shownCenter - shownRate / 2)) / shownRate) * W)}
			<rect x={a} y={H - 6} width={Math.max(2, Math.min(W, ((m.hi - (shownCenter - shownRate / 2)) / shownRate) * W) - a)} height="6" fill="var(--wave-3)" opacity="0.7" />
		{/each}
		{#if frame}<path class="w1" d={linePath(frame.bins.map((/** @type {number} */ t) => t / 10), W, H, lo, hi)} />{/if}
		{#if hover >= 0}<line x1={hover} x2={hover} y1="0" y2={H} stroke="var(--wave-2)" />{/if}
	</svg>
	<canvas bind:this={canvas} width={W} height={H}></canvas>
	<p class="status-line">
		{#if hover >= 0}Pointer: {formatHz(binHz(hover, W, shownCenter, shownRate))}.{/if}
		{#if frame}Centre {formatHz(shownCenter)}, {formatHz(shownRate)} wide, {frame.tuner === 'demo' ? 'simulated demo band' : `tuner ${frame.tuner}`}.
			{#if peak && floor !== null}Strongest: {formatHz(binHz(peak.index, frame.bins.length, shownCenter, shownRate))} at {peak.db.toFixed(0)} dBFS, {(peak.db - floor).toFixed(0)} dB above the noise floor.{/if}
		{:else if source === 'rtl'}Your RTL-SDR is reached through rtl_tcp at {status?.rtl_tcp ?? '127.0.0.1:1234'}; start.scm starts it for you.
		{:else}The demo band simulates typical signals so you can learn the display without a dongle.{/if}
	</p>
	{#if marks.length}<p class="small muted">Purple marks at the bottom: {marks.map((m) => m.name).join(', ')}.</p>{/if}
</div>
