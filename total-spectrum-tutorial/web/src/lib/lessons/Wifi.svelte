<script>
	import WifiDemo from '#lib/demos/WifiDemo.svelte';
</script>

<p>Wi-Fi is the IEEE 802.11 family of standards. Since 2018 the Wi-Fi Alliance numbers the generations: Wi-Fi 4 (802.11n), 5 (802.11ac), 6 (802.11ax) and 7 (802.11be). Each one is a set of radio tricks from earlier lessons.</p>

<h2>Bands and channels</h2>
<ul>
	<li><b>2.4 GHz:</b> goes through walls best, but is crowded (Bluetooth, microwave ovens, neighbours) and has only three non-overlapping 20 MHz channels: 1, 6 and 11.</li>
	<li><b>5 GHz:</b> many more channels, room for 80 and 160 MHz widths, a bit shorter range. Some channels (DFS) must give way to weather radar.</li>
	<li><b>6 GHz</b> (Wi-Fi 6E and 7): 1200 MHz of fresh spectrum, 5925–7125 MHz in the US, with no older devices to slow things down. The only place 320 MHz channels fit.</li>
</ul>

<h2>OFDM: many slow carriers</h2>
<p>Since 802.11a and g, Wi-Fi splits each channel into many closely packed <b>subcarriers</b>, each carrying its own QAM symbols slowly. Slow symbols shrug off the echoes from walls that would smear one fast signal. This is <b>OFDM</b>, covered in depth in the expert module.</p>

<h2>What Wi-Fi 6 added</h2>
<ul>
	<li><b>OFDMA:</b> the access point splits a channel into resource units and serves several devices in one transmission, cutting waiting time in a busy house.</li>
	<li><b>1024-QAM:</b> 10 bits per symbol for devices close to the router.</li>
	<li><b>Uplink MU-MIMO, BSS colouring, Target Wake Time:</b> more devices at once, less interference from neighbours, longer battery life for phones and sensors.</li>
</ul>

<h2>What Wi-Fi 7 adds</h2>
<ul>
	<li><b>320 MHz channels</b> at 6 GHz: twice Wi-Fi 6's widest.</li>
	<li><b>4096-QAM:</b> 12 bits per symbol, about 20% more speed than 1024-QAM, at very short range.</li>
	<li><b>Multi-Link Operation (MLO):</b> one connection spread across 2.4, 5 and 6 GHz at once, or switching instantly to whichever is clearest. Better speed and, above all, steadier latency.</li>
	<li><b>Preamble puncturing</b> for single users and <b>multi-RU</b>: a wide channel can skip a busy slice instead of shrinking.</li>
	<li>Theoretical top rate about <b>46 Gb/s</b>, versus 9.6 Gb/s for Wi-Fi 6. Real homes see a fraction of either; the gains you notice are steadier speed and lower lag in crowded places.</li>
</ul>

<WifiDemo />
<p class="small muted">None of your three receivers reaches 2.4 GHz and up, but your laptop's own Wi-Fi card is a receiver too: the experiment uses it.</p>
