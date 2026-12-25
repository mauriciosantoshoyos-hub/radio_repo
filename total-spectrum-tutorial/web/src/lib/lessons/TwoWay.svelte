<script>
	import RepeaterDemo from '#lib/demos/RepeaterDemo.svelte';
</script>

<p>Two-way radio is a conversation where only one person can speak at a time. These are the tools that make it work.</p>

<h2>Simplex</h2>
<p><b>Simplex</b> means radio to radio on one frequency. You press <b>PTT</b> (push to talk), speak, release, and listen. If two people transmit at once, FM's capture effect means usually only the stronger is heard, and neither of the talkers knows. Hence "over" and listening before you talk.</p>

<h2>Repeaters</h2>
<p>A <b>repeater</b> sits somewhere high, receives on one frequency and simultaneously retransmits on another, usually with more power and a much better antenna. Two handhelds that can't reach each other can both reach the repeater, often across a whole county. GMRS repeaters talk on the 462 MHz main channels (15–22) and listen 5 MHz higher, on 467 MHz. Programming a channel as "+5 MHz" (written 15R–22R) makes your radio listen on 462 and talk on 467.</p>
<p>A repeater needs a <b>duplexer</b>: a set of very sharp filters that let its receiver hear a whisper on 467 MHz while its own transmitter blasts 462 MHz into the same antenna a few metres away.</p>

<h2>Tones: CTCSS and DCS</h2>
<p>Many groups share the same GMRS channels. <b>CTCSS</b> (sub-audible tones from 67.0 to 254.1 Hz) and <b>DCS</b> (slow digital codes) let a receiver open its squelch only when the right tone comes with the signal. A repeater uses a tone as a door key so it ignores stray signals.</p>
<p>Tones are not privacy. Anyone listening without a tone, like your WS1040, still hears everything on the channel. Before transmitting, listen with the tone turned off (or use the radio's monitor button) so you don't talk over someone you can't hear.</p>

<RepeaterDemo />

<h2>Squelch and the courtesy tail</h2>
<p><b>Squelch</b> mutes the hiss between transmissions. Set too low it opens on noise; too high and weak stations never get through. After you let go of PTT, many repeaters keep transmitting for a second or two, the <b>tail</b>, which tells you the repeater heard you.</p>
<div class="callout"><p><b>Good habits:</b> listen first, pause between transmissions so others can break in, keep it short, and give your call sign.</p></div>
