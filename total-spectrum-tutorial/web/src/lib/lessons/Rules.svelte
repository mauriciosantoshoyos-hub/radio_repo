<script>
	import GmrsTable from '#lib/demos/GmrsTable.svelte';
</script>

<p>Listening is legal almost everywhere. Transmitting is not: every transmission needs a licence that covers that frequency. Here is what yours covers, and how to stay safe.</p>

<h2>Your GMRS licence</h2>
<ul>
	<li>It lets you and your immediate family members transmit on GMRS channels with radios certified for GMRS, like your UV-9G (FCC Part 95 Subpart E).</li>
	<li>No exam. The licence lasts 10 years.</li>
	<li><b>Identify:</b> say your call sign at the end of a transmission or a series of them, and at least every 15 minutes.</li>
	<li>No music, no business advertising, no profanity, and no interfering with others. Emergency messages always have priority.</li>
	<li>Repeaters: use one only with its owner's permission.</li>
</ul>
<p>The GMRS channel plan has 22 channels plus 8 repeater pairs, and each group has its own power limit:</p>

<GmrsTable />

<h2>What you may only listen to</h2>
<p>With only a GMRS licence, the amateur (ham) bands, marine, aircraft, public safety, business and weather frequencies are <b>receive only</b> for you. Your UV-9G can technically transmit outside GMRS, so set those channels to "TX off". If you want to transmit on 2 m and 70 cm, the amateur Technician licence is the next step, and it also exempts you from Florida's law on police-band radios in vehicles.</p>
<div class="callout legal">
	<p><b>Florida scanners:</b> Florida Statutes 843.16 makes it a misdemeanour to install or carry, in a vehicle or a business, a radio tuned to police, fire or state-agency frequencies, unless you are exempt (for example, an amateur licence holder). GMRS does not exempt you. Listening at home is fine.</p>
</div>
<p>Two more rules shape this course: never try to decrypt encrypted traffic, and never transmit to interfere with anyone, which is called jamming and is a federal crime.</p>

<h2>RF safety</h2>
<div class="callout safety">
	<ul>
		<li>Radio waves heat tissue when strong and close. At 5 W, keep the antenna a few centimetres from your face and away from your eyes, and transmit in short bursts, as the UV-9G manual says.</li>
		<li>Never transmit without an antenna: the radio can damage itself.</li>
		<li>Outdoor antennas: stay far from power lines and disconnect them before storms.</li>
		<li>Never put an RTL-SDR or scanner right next to a transmitting radio; the strong signal can overload or even damage the receiver.</li>
	</ul>
</div>
