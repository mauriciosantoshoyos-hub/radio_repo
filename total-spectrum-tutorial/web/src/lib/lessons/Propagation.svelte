<script>
	import PropagationDemo from '#lib/demos/PropagationDemo.svelte';
	import LinkBudgetDemo from '#lib/demos/LinkBudgetDemo.svelte';
</script>

<p>Once a wave leaves the antenna, three things decide whether it arrives: it spreads out, it is blocked or absorbed, and it may be bent or reflected.</p>

<h2>Spreading out</h2>
<p>Even in empty space, a wave's power spreads over an ever-larger sphere. Double the distance and the same power covers four times the area, so each square metre gets a quarter: <b>−6 dB per doubling of distance</b>. This is <b>free-space path loss</b>:</p>
<p class="formula">loss (dB) = 20 log10(km) + 20 log10(MHz) + 32.44</p>
<p>The frequency term is not the wave "tiring out": it is that a receiving antenna for a higher frequency is smaller and catches less of the passing wave.</p>

<h2>The radio horizon</h2>
<p>VHF and UHF waves mostly travel in straight lines, so the curve of the earth hides the far side. The air bends them a little, which puts the <b>radio horizon</b> at about 4.12 × √(height in metres) km. Two handhelds at head height reach about 10 km over flat open ground; a repeater on a 30 m tower sees about 23 km to the horizon by itself. Height is the cheapest range there is.</p>

<PropagationDemo />

<h2>Bending, bouncing and blocking</h2>
<ul>
	<li><b>Ground wave (LF and MF):</b> long waves follow the earth's surface for hundreds of kilometres. That is how AM broadcast covers a region by day.</li>
	<li><b>Skywave (HF):</b> the ionosphere, charged layers 100–400 km up, can bend HF waves back down, so shortwave and night-time AM can cross oceans. It changes with the sun, the season and the hour.</li>
	<li><b>Reflection and multipath:</b> buildings reflect UHF. Several copies arrive a moment apart and add or cancel, which is why moving a handheld a few centimetres can change a weak signal ("picket-fencing" when you drive).</li>
	<li><b>Diffraction:</b> waves bend a little around edges. Long waves bend more, which is why VHF fills in behind hills better than UHF.</li>
	<li><b>Absorption:</b> leaves, walls, bodies and rain absorb energy, much more at higher frequencies. 2.4 GHz Wi-Fi is absorbed by water, the same reason microwave ovens use it.</li>
</ul>

<h2>Putting numbers on it</h2>
<p>A <b>link budget</b> adds it all up: power, antenna gains, path loss and extra losses, against what the receiver needs. You will build a full one in the expert module; here is a first look.</p>
<LinkBudgetDemo />
