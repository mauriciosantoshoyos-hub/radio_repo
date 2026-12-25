<script>
	import DopplerDemo from '#lib/demos/DopplerDemo.svelte';
</script>

<h2>Phones: cells and reuse</h2>
<p>A mobile network divides the land into <b>cells</b>, each served by low-power antennas on a tower or rooftop. Because power is kept low, the same frequencies can be used again a few cells away: <b>frequency reuse</b>. As you move, your phone is handed from cell to cell. Busy cities use smaller cells so the same spectrum serves more people.</p>
<p>4G LTE and 5G NR both use OFDM and OFDMA, like Wi-Fi. 5G's bands come in three groups:</p>
<ul>
	<li><b>Low band (600–900 MHz):</b> long range, good indoors, modest speed.</li>
	<li><b>Mid band (about 1.7–4 GHz, including C-band at 3.7–3.98 GHz):</b> the balance most 5G runs on.</li>
	<li><b>Millimetre wave (24 GHz and up):</b> huge bandwidth and very short range; blocked by walls, leaves and even a hand.</li>
</ul>
<p>Phones also use <b>MIMO</b> and <b>beamforming</b>, steering energy toward each user with arrays of small antennas.</p>
<div class="callout legal"><p>US scanners must not tune the 800 MHz cellular bands (47 CFR 15.121), and intercepting phone calls is illegal. The WS1040 blocks them.</p></div>

<h2>GPS: signals below the noise</h2>
<p>GPS satellites are 20,200 km up and transmit only a few tens of watts. By the time the L1 signal at 1575.42 MHz arrives it is around −130 dBm, weaker than the receiver's own noise. GPS works because each satellite spreads its data with a known code; correlating against that code pulls the signal out of the noise. Timing those codes from four or more satellites gives position.</p>

<h2>Satellites you can hear</h2>
<p>The International Space Station's amateur radio station often transmits on <b>145.800 MHz FM</b>, well inside your WS1040's range. Contacts with schools (ARISS) and occasional picture (SSTV) events are announced in advance. Because the ISS moves at about 7.66 km/s, the frequency you hear shifts by a few kHz during a pass: the <b>Doppler effect</b>.</p>
<DopplerDemo />
