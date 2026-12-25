<script>
	import BluetoothDemo from '#lib/demos/BluetoothDemo.svelte';
</script>

<p>Bluetooth shares the 2.4 GHz ISM band with Wi-Fi but makes very different choices: tiny power (often 1–10 mW), short range, and constant <b>frequency hopping</b> to dodge interference.</p>

<h2>Classic Bluetooth (BR/EDR)</h2>
<p>Classic Bluetooth, still used for most audio, has 79 channels of 1 MHz from 2402 to 2480 MHz and hops among them 1600 times a second in a pattern both ends know. If one channel is busy with Wi-Fi, only a sliver of time is lost, and <b>adaptive frequency hopping</b> learns to skip bad channels entirely. It uses GFSK (smoothed frequency-shift keying) and, for faster "EDR" rates, phase-shift keying.</p>

<h2>Bluetooth Low Energy (BLE)</h2>
<p>BLE, since Bluetooth 4.0, was designed for devices that run for months on a coin cell. It uses 40 channels of 2 MHz. Three of them, 37, 38 and 39 (2402, 2426 and 2480 MHz), are <b>advertising channels</b>, placed in the gaps beside Wi-Fi channels 1, 6 and 11. Devices announce themselves there in short bursts; the other 37 channels carry connections. Later versions added a 2 Mb/s mode (LE 2M) and a long-range coded mode (LE Coded) that trades speed for distance.</p>

<BluetoothDemo />

<h2>LE Audio and Channel Sounding</h2>
<p><b>LE Audio</b> (Bluetooth 5.2 and later) carries sound over BLE with the efficient LC3 codec and adds <b>Auracast</b> broadcast audio: one transmitter, any number of listeners. <b>Bluetooth 6.0</b> adds <b>Channel Sounding</b>: two devices measure the distance between them by phase-based ranging (comparing phases across many frequencies) and round-trip timing, accurate enough for a door lock to know you are at the door, not inside the house.</p>
<p>Signal strength (RSSI) alone is a poor ruler, since bodies and walls change it by many dB; the experiment shows why.</p>
