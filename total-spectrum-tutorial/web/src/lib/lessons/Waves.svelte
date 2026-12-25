<script>
	import WaveDemo from '#lib/demos/WaveDemo.svelte';
</script>

<p>Every radio you own, from the UV-9G in your hand to the Wi-Fi in your walls, works by making <b>electromagnetic waves</b>. This first lesson is about what those waves are.</p>

<h2>Fields that push each other along</h2>
<p>Push electric charges back and forth in a wire and two things happen around it. The moving charges make a <b>magnetic field</b>, and the changing magnetic field makes an <b>electric field</b>. James Clerk Maxwell showed in the 1860s that each changing field creates the other, so once started the pair keeps going on its own, moving away from the wire. Nothing has to carry it: it crosses empty space, which is how we hear spacecraft billions of kilometres away.</p>
<p>The two fields point at right angles to each other and to the direction of travel. The direction the electric field points is the wave's <b>polarization</b>, which you will meet again with antennas.</p>

<h2>The speed of light</h2>
<p>These waves always travel at the speed of light, <b>c = 299,792,458 m/s</b> in a vacuum and almost exactly that in air. Radio waves <i>are</i> light, just at a frequency your eyes can't see. A stronger transmitter makes the fields stronger; it does not make the wave faster.</p>

<h2>Frequency and wavelength</h2>
<p>The <b>frequency</b> is how many times per second the fields swing back and forth, in hertz (Hz). One megahertz (MHz) is a million cycles per second. Because every wave moves at the same speed, a faster swing means the crests are closer together. The distance between crests is the <b>wavelength</b>:</p>
<p class="formula">wavelength (m) = 299.79 ÷ frequency (MHz)</p>
<p>So NOAA weather radio at 162.55 MHz has waves about 1.84 m long, GMRS at 462 MHz about 65 cm, and 2.4 GHz Wi-Fi about 12.5 cm. Try it below.</p>

<WaveDemo />

<h2>Why wavelength matters</h2>
<p>Wavelength sets the size of almost everything in radio. Antennas work best when they are a half or a quarter of a wavelength long (lesson 6). Waves bend around objects smaller than their wavelength and are blocked by bigger ones, so long waves follow hills while short waves need a clear path. Water and walls absorb short waves more. Keep "how long is the wave?" in mind and much of radio starts to make sense.</p>
<div class="callout"><p><b>In one line:</b> a radio wave is linked electric and magnetic fields moving at the speed of light; its frequency and wavelength are tied together by λ = c ÷ f.</p></div>
