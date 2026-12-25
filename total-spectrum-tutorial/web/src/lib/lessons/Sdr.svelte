<script>
	import SdrPanel from '#lib/demos/SdrPanel.svelte';
	import { devices } from '#lib/bands.js';
</script>

<p>You have three receivers that overlap but are good at different things. A <b>software-defined radio (SDR)</b> like the RTL-SDR turns a slice of spectrum into numbers and lets a computer be the radio. The <b>Spectrum Lab</b> below shows what it sees, live.</p>

<h2>What each can do</h2>
<div class="table-wrap">
	<table>
		<thead><tr><th></th><th>{devices.ws1040.name}</th><th>{devices.uv9g.name}</th><th>{devices.sdr.name}</th></tr></thead>
		<tbody>
			<tr><td>Tunes</td><td>About 25–1300 MHz with gaps; US cellular bands blocked by law</td><td>130–180 and 400–521 MHz, plus FM broadcast</td><td>About 24–1766 MHz (R820T2 / R828D tuners); HF with direct sampling or an upconverter</td></tr>
			<tr><td>Hears at once</td><td>One channel (scans fast)</td><td>One channel (or two with dual watch)</td><td>A slice up to about 2.4 MHz wide, every signal in it</td></tr>
			<tr><td>Modes</td><td>AM, FM, narrow FM; P25 Phase I trunking (your firmware's manual lists any extras)</td><td>Analogue FM only, with CTCSS/DCS</td><td>Anything software can decode: AM, FM, SSB, P25 Phase I and II and DMR (SDRTrunk), ADS-B (dump1090), weather satellites…</td></tr>
			<tr><td>Transmits</td><td>No</td><td>Yes: you may transmit on GMRS</td><td>No</td></tr>
			<tr><td>Needs</td><td>Batteries</td><td>Batteries</td><td>A computer and software</td></tr>
			<tr><td>Best for</td><td>Following trunked public safety anywhere, in your pocket</td><td>Talking on GMRS, quick listening</td><td>Seeing the spectrum, learning, decoding data modes</td></tr>
		</tbody>
	</table>
</div>
<p>So the RTL-SDR covers almost everything the other two can hear and more, and it shows you whole bands at once. What it can't do is fit in your pocket by itself, transmit, or play encrypted traffic. One dongle can follow a trunked system only when all its frequencies fall inside one 2.4 MHz slice; bigger systems need two or more dongles.</p>
<div class="callout legal"><p>An SDR can tune frequencies a scanner is not allowed to, such as cellular. Listening to phone calls is illegal (and they are encrypted anyway). Stick to the services in this course.</p></div>

<h2>The Spectrum Lab</h2>
<p>The top half shows power across the slice right now; the waterfall below scrolls that line downward over time, so a steady station is a vertical stripe and a two-way user is a dash that comes and goes. With no dongle, choose the <b>demo band</b>: it simulates typical signals (labelled as simulated) so you can learn the display first.</p>
<SdrPanel preset={162_475_000} />
<p class="small muted">With a real dongle, start.scm starts <code>rtl_tcp</code> for you and the app reads from it at 127.0.0.1:1234. The README explains the one-time Guix setup that lets your user open the dongle.</p>
