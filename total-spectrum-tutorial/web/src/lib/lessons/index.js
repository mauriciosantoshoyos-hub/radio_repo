// Lesson bodies by lesson id (see course.js for each lesson's details).
import Waves from './Waves.svelte';
import Spectrum from './Spectrum.svelte';
import Decibels from './Decibels.svelte';
import Rules from './Rules.svelte';
import Modulation from './Modulation.svelte';
import Antennas from './Antennas.svelte';
import Propagation from './Propagation.svelte';
import TwoWay from './TwoWay.svelte';
import Receivers from './Receivers.svelte';
import Amplifiers from './Amplifiers.svelte';
import Digital from './Digital.svelte';
import Trunking from './Trunking.svelte';
import Sdr from './Sdr.svelte';
import Wifi from './Wifi.svelte';
import Bluetooth from './Bluetooth.svelte';
import Cellular from './Cellular.svelte';
import Fourier from './Fourier.svelte';
import IqSdr from './IqSdr.svelte';
import OfdmMimo from './OfdmMimo.svelte';
import LinkBudget from './LinkBudget.svelte';

export const bodies = {
	waves: Waves, spectrum: Spectrum, decibels: Decibels, rules: Rules,
	modulation: Modulation, antennas: Antennas, propagation: Propagation,
	twoway: TwoWay, receivers: Receivers, amplifiers: Amplifiers, digital: Digital, trunking: Trunking, sdr: Sdr,
	wifi: Wifi, bluetooth: Bluetooth, cellular: Cellular,
	fourier: Fourier, 'iq-sdr': IqSdr, 'ofdm-mimo': OfdmMimo, 'link-budget': LinkBudget
};
