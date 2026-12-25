<script>
	import AntennaDemo from '#lib/demos/AntennaDemo.svelte';
</script>

<p>An <b>antenna</b> turns electrical current into a radio wave and back. Every antenna works both ways: the one that transmits best on a frequency also receives best on it.</p>

<h2>How a wire radiates</h2>
<p>Feed a high-frequency current into a wire and the charges slosh back and forth along it. Charges that speed up and slow down create changing fields that peel off into space as a wave. A straight wire on its own does this poorly unless its length suits the frequency.</p>

<h2>Why length matters: resonance</h2>
<p>Think of a jump rope. Shake it at the right rate and a big, steady wave forms; shake it at the wrong rate and you just get wobbles. A wire is the same. When it is <b>half a wavelength</b> long, a current pulse sent out from the middle reaches the ends and comes back exactly in step with the next push. The wire <b>resonates</b>: currents build up, the antenna looks like a plain resistance of about 50–75 Ω to the radio, and it radiates efficiently. That is the <b>half-wave dipole</b>, the reference every other antenna is compared with.</p>
<p>Cut the dipole in half and stand one half over a metal surface, a <b>ground plane</b>, and the surface acts like a mirror that supplies the missing half. That gives the <b>quarter-wave</b> antenna: a car's roof whip, or the ground plane you can build for weather radio. A handheld's whip is a quarter-wave (or shorter) element working against the radio's body and your hand.</p>
<p>So antenna size follows wavelength. AM broadcast towers are tens of metres tall, an FM dipole is about 1.5 m, a GMRS whip 15–17 cm, a Wi-Fi antenna about 3 cm, and a 5G millimetre-wave antenna a few millimetres, packed by the dozen into a phone. Real wires resonate slightly shorter than the ideal fraction, by about 5%: the end-effect factor in the calculator.</p>

<AntennaDemo />

<h2>Too short? Load it</h2>
<p>A quarter wave at 162 MHz is 44 cm, too long for a pocket. Short antennas add a coil (a <b>loading coil</b>) to fool the radio into seeing resonance. They work, but less efficiently and over a narrower range. The UV-9G's rubber duck is a compromise like that.</p>

<h2>Matching and SWR</h2>
<p>Radio cable is built for 50 Ω. When the antenna doesn't present 50 Ω, part of the power bounces back toward the radio. The <b>standing-wave ratio (SWR)</b> measures this: 1:1 is perfect, at 2:1 about 11% bounces back, at 3:1 about 25%. A high SWR on transmit wastes power and can stress the radio's amplifier. On receive it just costs a little sensitivity.</p>

<h2>Gain, patterns and polarization</h2>
<p>An antenna can't create power, but it can aim it. A dipole radiates in a doughnut: strong to the sides, nothing off its ends. A Yagi (the TV antenna shape) squeezes the doughnut into a beam: more <b>gain</b> one way, less elsewhere. The <b>polarization</b> follows the antenna: vertical whips send and hear vertical waves. Crossing polarizations, one vertical and one horizontal, can cost 10–20 dB, which the first experiment lets you measure.</p>
