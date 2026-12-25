<script>
	import ShannonDemo from '#lib/demos/ShannonDemo.svelte';
</script>

<p>Modern high-speed radio, from Wi-Fi 6 and 7 to 4G and 5G, rests on three ideas: Shannon's limit, OFDM, and MIMO.</p>

<h2>Shannon's limit</h2>
<p>In 1948 Claude Shannon proved how many bits per second a channel can carry without errors:</p>
<p class="formula">C = B × log2(1 + SNR)</p>
<p>Capacity grows <b>directly with bandwidth B</b> but only <b>logarithmically with signal-to-noise ratio</b>: every doubling of power adds about one bit per second per hertz. That one equation explains Wi-Fi 7's 320 MHz channels and 5G's hunger for spectrum. Real systems now come within a few dB of the limit.</p>
<ShannonDemo />

<h2>OFDM</h2>
<p>Sending 20 million symbols per second on one carrier would fail indoors: echoes from walls arrive tens or hundreds of nanoseconds late and smear each symbol into the next. <b>OFDM</b> instead divides the channel into hundreds or thousands of <b>subcarriers</b>, each carrying slow symbols. Their spacing is chosen so each subcarrier's spectrum has nulls exactly at its neighbours' centres (<b>orthogonal</b>), so they overlap without interfering. A short <b>guard interval</b> (cyclic prefix) before each symbol soaks up the echoes. An FFT, the same tool as the Spectrum Lab, separates the subcarriers at the receiver. Wi-Fi 6 and 7 use 78.125 kHz subcarrier spacing, four times denser than earlier Wi-Fi, for longer, more robust symbols.</p>

<h2>OFDMA</h2>
<p>With <b>OFDMA</b>, groups of subcarriers (<b>resource units</b>) go to different users in the same transmission. A phone needing a trickle of data gets a small slice instead of waiting its turn for the whole channel. Wi-Fi 7's <b>multi-RU</b> lets one user take several non-adjacent slices, and <b>preamble puncturing</b> lets a wide channel simply skip a 20 MHz piece someone else is using.</p>

<h2>MIMO and beamforming</h2>
<p>With several antennas at each end, signals take slightly different paths. If those paths are different enough, the receiver can solve for several independent <b>spatial streams</b> at once on the same frequency, multiplying capacity, up to one stream per antenna pair. <b>MU-MIMO</b> sends different streams to different users simultaneously. <b>Beamforming</b> adjusts each antenna's phase so the waves add up toward the user and cancel elsewhere. Wi-Fi 6 and Wi-Fi 7 both allow up to 8 streams, though home devices usually have 2.</p>
