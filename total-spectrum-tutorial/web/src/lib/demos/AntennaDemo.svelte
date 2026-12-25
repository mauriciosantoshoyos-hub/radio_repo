<!-- Lesson "antennas": antenna lengths for any frequency, drawn to scale. -->
<script>
	import { antennaLengths, formatLength, formatHz } from '#lib/rf.js';

	const presets = [
		['FM broadcast', 98e6],
		['NOAA weather', 162.475e6],
		['2 m ham / ISS', 145.8e6],
		['GMRS', 462.6e6],
		['800 MHz P25', 855e6],
		['ADS-B', 1090e6],
		['Wi-Fi 2.4 GHz', 2.44e9]
	];
	let mhz = $state(462.6);
	let shorten = $state(0.95);
	let a = $derived(antennaLengths(mhz * 1e6, shorten));
	// Drawing scale: the box is 2 m tall, with a 1.75 m person for size.
	const H = 220;
	const metre = H / 2;
</script>

<div class="demo">
	<h3>Antenna length calculator</h3>
	<div class="chips">
		{#each presets as [name, f] (name)}<button aria-pressed={Math.abs(mhz * 1e6 - f) < 1} onclick={() => (mhz = f / 1e6)}>{name}</button>{/each}
	</div>
	<div class="controls">
		<label>Frequency (MHz) <input type="number" min="1" max="10000" step="any" bind:value={mhz} /></label>
		<label>End-effect factor: {shorten} <input type="range" min="0.9" max="1" step="0.01" bind:value={shorten} /></label>
	</div>
	<div class="readout">
		<div><b>{formatLength(a.wave)}</b><span>full wavelength at {formatHz(mhz * 1e6)}</span></div>
		<div><b>{formatLength(a.half)}</b><span>half-wave dipole, tip to tip</span></div>
		<div><b>{formatLength(a.quarter)}</b><span>quarter-wave whip or ground-plane element</span></div>
		<div><b>{formatLength(a.fiveEighths)}</b><span>5/8-wave whip (needs a matching coil)</span></div>
	</div>
	<svg class="plot" viewBox="0 0 600 {H + 20}" role="img" aria-label="Antennas to scale beside a person">
		<line class="axis" x1="0" x2="600" y1={H} y2={H} />
		<!-- person, 1.75 m -->
		<circle cx="60" cy={H - 1.75 * metre + 12} r="12" fill="var(--muted)" />
		<rect x="52" y={H - 1.75 * metre + 24} width="16" height={1.75 * metre - 24} rx="6" fill="var(--muted)" />
		<text x="40" y={H + 14}>1.75 m person</text>
		<!-- dipole, vertical, centre fed -->
		<line x1="200" x2="200" y1={H - Math.min(2, a.half) * metre} y2={H} stroke="var(--wave)" stroke-width="5" />
		<circle cx="200" cy={H - (Math.min(2, a.half) * metre) / 2} r="4" fill="var(--wave-2)" />
		<text x="160" y={H + 14}>half-wave dipole</text>
		<!-- quarter wave over ground plane -->
		<line x1="360" x2="360" y1={H - 4 - Math.min(2, a.quarter) * metre} y2={H - 4} stroke="var(--wave)" stroke-width="5" />
		<line x1={360 - Math.min(1, a.quarter) * metre} x2={360 + Math.min(1, a.quarter) * metre} y1={H - 4} y2={H - 4} stroke="var(--wave-3)" stroke-width="4" />
		<text x="310" y={H + 14}>quarter-wave + ground plane</text>
		<!-- the UV-9G's stock antenna, about 17 cm -->
		<line x1="520" x2="520" y1={H - 0.17 * metre} y2={H} stroke="var(--wave-2)" stroke-width="5" />
		<text x="470" y={H + 14}>UV-9G stock (≈17 cm)</text>
		{#if a.half > 2}<text x="210" y="14">(dipole taller than the box: {formatLength(a.half)})</text>{/if}
	</svg>
	<p class="small muted">The end-effect factor shortens a real wire a few percent below the ideal fraction of a wavelength. Trim long, then cut down while watching the SWR.</p>
</div>
