<!-- Spectrum Lab on its own page. -->
<script>
	import SdrPanel from '#lib/demos/SdrPanel.svelte';
</script>

<h1>Spectrum Lab</h1>
<p>See a slice of the radio spectrum live, from your RTL-SDR through <code>rtl_tcp</code>, or from the built-in demo band when no dongle is connected. The lesson <a href="/learn/sdr">Your three receivers compared</a> explains the display.</p>
<SdrPanel preset={462_637_500} keyup={true} />
<div class="callout safety">
	<p>Keying your UV-9G to watch your own signal? Use Low power, keep it a few metres from the dongle, listen first and give your call sign.</p>
</div>
