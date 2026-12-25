<script>
	import ModulationDemo from '#lib/demos/ModulationDemo.svelte';
</script>

<p>A steady radio wave, the <b>carrier</b>, carries no information. It is like a constant hum: you can tell it is there, and that's all. To send a voice you have to change the carrier in step with the voice. That change is <b>modulation</b>, and a receiver's <b>demodulator</b> undoes it.</p>

<h2>AM: change the strength</h2>
<p>In <b>amplitude modulation</b> the voice makes the carrier stronger and weaker. The outline of the wave, its <b>envelope</b>, has the shape of the audio. A receiver only has to follow that outline, which is why the first radios were so simple.</p>
<p>AM's weakness is noise. Lightning, motors and power lines all make bursts of amplitude, and an AM receiver can't tell them from the voice. Its strength is that two stations on the same channel are both heard. Aviation keeps AM for that reason: a controller hears that two pilots spoke at once.</p>

<h2>FM: change the frequency</h2>
<p>In <b>frequency modulation</b> the carrier stays the same strength, and the voice pushes its frequency slightly up and down. How far it swings is the <b>deviation</b>: about ±2.5 kHz for narrow GMRS channels, ±5 kHz for wide ones, ±75 kHz for FM broadcast. Because the receiver only cares about frequency, it can clip off all amplitude noise. Once a signal is strong enough, FM sounds clean and quiet.</p>
<p>FM also has the <b>capture effect</b>: the stronger of two signals takes over the receiver completely. Good for a clean channel, bad when you need to know someone else is there.</p>

<ModulationDemo />

<h2>Sidebands and bandwidth</h2>
<p>Look at the spectrum in the demo. Modulation always spreads a signal over a range of frequencies around the carrier, called <b>sidebands</b>. For AM, they reach as far either side as the highest audio frequency, so 3 kHz of voice needs 6 kHz. For FM, <b>Carson's rule</b> estimates the width as 2 × (deviation + highest audio). That is why the FCC sets channel widths, and why GMRS channels 8–14 must be narrow: 12.5 kHz leaves no room for wide deviation.</p>
<p>Overdo it, with AM above 100% or FM with too much deviation, and the sidebands spill into the neighbouring channels. That is called <b>splatter</b>.</p>
<div class="callout"><p><b>Coming later:</b> digital radio, Wi-Fi and Bluetooth are still modulation: they change amplitude, frequency or phase in set steps that stand for bits (lesson 11).</p></div>
