<script>
	import DbDemo from '#lib/demos/DbDemo.svelte';
</script>

<p>Radio signals span an enormous range. Your UV-9G puts out 5 W; a usable signal at a receiver can be a ten-millionth of a millionth of that. Writing those numbers out is miserable, so radio uses <b>decibels</b>.</p>

<h2>What a decibel is</h2>
<p>A decibel compares two powers on a logarithmic scale:</p>
<p class="formula">dB = 10 × log10(P1 ÷ P2)</p>
<p>Three facts carry most of the work: <b>+3 dB doubles</b> the power, <b>+10 dB multiplies it by ten</b>, and <b>−3 dB halves</b> it. +20 dB is 100 times, +30 dB is 1000 times. Because logarithms turn multiplying into adding, a chain of gains and losses becomes simple addition.</p>

<h2>dBm: decibels with a unit</h2>
<p>Add a reference and decibels become an absolute power. <b>dBm</b> means decibels relative to one milliwatt: 0 dBm = 1 mW, 30 dBm = 1 W, 37 dBm = 5 W. A strong signal at a receiver might be −60 dBm; a weak but usable narrow FM signal around −120 dBm.</p>
<p>You will also see <b>dBi</b> (antenna gain compared with an ideal antenna radiating equally in all directions), <b>dBd</b> (compared with a dipole; the same gain reads 2.15 dB higher in dBi) and <b>dBFS</b> (digital level compared with the largest value an analogue-to-digital converter can hold; the Spectrum Lab uses it).</p>

<DbDemo />

<h2>Why 10 dB is less than you think</h2>
<p>Going from Low (0.5 W) to High (5 W) is ten times the power but only 10 dB. Since free-space loss grows 6 dB every time the distance doubles, 10 dB buys about 3.2 times the free-space range, and in towns and trees often far less. A better antenna, or a few metres more height, is often worth more than more power. The experiment below lets you hear it.</p>
