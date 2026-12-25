<script>
	import SpectrumChart from '#lib/demos/SpectrumChart.svelte';
</script>

<p>The <b>spectrum</b> is the whole range of frequencies. Radio is only its lowest part. Different frequencies behave differently, so each service lives where its physics suits it, and governments share the space out so neighbours don't interfere.</p>

<h2>The bands</h2>
<p>The International Telecommunication Union names radio bands by factors of ten. A few you will use all the time:</p>
<ul>
	<li><b>HF (3–30 MHz), shortwave:</b> bends off the ionosphere and can cross oceans.</li>
	<li><b>VHF (30–300 MHz):</b> FM broadcast, aircraft, marine, the 2 m ham band, NOAA weather. Mostly line of sight.</li>
	<li><b>UHF (300 MHz–3 GHz):</b> GMRS, public-safety trunking, phones, GPS, Wi-Fi and Bluetooth at 2.4 GHz.</li>
	<li><b>SHF (3–30 GHz):</b> 5 and 6 GHz Wi-Fi, satellite TV, mid-band 5G.</li>
	<li><b>EHF (30–300 GHz):</b> millimetre-wave 5G and car radar.</li>
</ul>
<p>Above radio come infrared, visible light, ultraviolet, X-rays and gamma rays: the same kind of wave, ever higher in frequency and energy. Only from ultraviolet up does a wave carry enough energy per photon to break chemical bonds. Radio cannot, which is why the main RF safety concern is heating.</p>

<SpectrumChart />

<h2>Who decides</h2>
<p>In the US the FCC allocates the spectrum and licenses its use. Some bands need a licence for each user (GMRS, amateur radio), some license the service and not the user (FRS, CB, Wi-Fi), and some are for listening only, at least for you. The law even reaches receivers: scanners sold in the US must not be able to tune the 800 MHz cellular bands (47 CFR 15.121). Your WS1040 and its programmer both refuse those frequencies.</p>
<p>The purple bars on the chart show what each of your three receivers can tune. Notice how much of the spectrum none of them reaches: Wi-Fi and Bluetooth need the tools in the Wi-Fi and Bluetooth lessons.</p>
