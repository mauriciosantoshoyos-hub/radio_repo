"""The GMRS Rules tab: a plain summary of the law for GMRS licensees, with sources.

Every rule names the section it comes from. Read from the official
texts on 2026-12-25: 47 CFR Part 95 Subpart E (GMRS), 47 U.S.C. 301 and
333, 18 U.S.C. 1464, and Florida Statutes 316.304, 316.305 and 843.16.
Not legal advice. See spec: GMRS Rules.
"""

from __future__ import annotations

from .tutorial import Bullets, Head, Lesson, Link, Para, Rule, Tip, Try

CHECKED_ON = "2026-12-25"
ECFR_SUBPART_E = "https://www.ecfr.gov/current/title-47/chapter-I/subchapter-D/part-95/subpart-E"


def _cfr(section: str) -> str:
    return f"https://www.law.cornell.edu/cfr/text/47/{section}"


PAGES: tuple[Lesson, ...] = (
    Lesson("overview", "GMRS Rules", "Read this first", (
        Para("This tab sums up the rules for using the UV-9G under a GMRS license, in plain words, "
             f"with the section each comes from. It was checked against the official texts on {CHECKED_ON}."),
        Tip("This is not legal advice. Rules change. The official text is 47 CFR Part 95 Subpart E; "
            "if anything here differs from it, the official text wins."),
        Link("47 CFR Part 95 Subpart E (official, eCFR)", ECFR_SUBPART_E,
             "The GMRS rules themselves, always the current version."),
    )),
    Lesson("license", "GMRS Rules", "Your license", (
        Rule("You need a license to transmit on radio in the US.", "47 U.S.C. 301"),
        Rule("New GMRS licenses go only to individuals at least 18 years old. A license normally "
             "lasts ten years from the date it is granted or renewed.", "47 CFR 95.1705"),
        Rule("You may let your immediate family use your station under your license: spouse, "
             "children, grandchildren, stepchildren, parents, grandparents, stepparents, brothers, "
             "sisters, aunts, uncles, nieces, nephews and in-laws.", "47 CFR 95.1705"),
        Rule("Anyone may use a GMRS station to send an emergency message.", "47 CFR 95.1705"),
        Rule("If someone under 18 uses your station, you are responsible for how it is used.",
             "47 CFR 95.1743"),
        Rule("You may share your station with other people eligible for GMRS only free, at cost, or "
             "in exchange, and only with a written agreement kept with your station records.",
             "47 CFR 95.1705"),
        Para("Renew before the ten years are up, through the FCC's licensing system. You can look up "
             "your own license and its expiry date in the FCC's license search."),
    )),
    Lesson("identify", "GMRS Rules", "Saying your call sign", (
        Rule("Say your call sign at the end of a transmission or a series of transmissions. In a "
             "series longer than 15 minutes, say it at least once every 15 minutes. A unit number "
             "may follow it.", "47 CFR 95.1751"),
        Rule("Say it in English, or send it in international Morse code as an audible tone.",
             "47 CFR 95.1751"),
        Para("Example: \"…OK, heading home. WRXX123.\" Use your own call sign. Family members using "
             "your license say your call sign, and may add a unit number, such as \"WRXX123 unit 2\"."),
    )),
    Lesson("channels", "GMRS Rules", "Channels, power and bandwidth", (
        Bullets((
            "Channels 1–7, 462.5625–462.7125 MHz: handhelds at most 5 W ERP; bandwidth 20 kHz (Wide).",
            "Channels 8–14, 467.5625–467.7125 MHz: handhelds at most 0.5 W ERP; bandwidth 12.5 kHz (Narrow).",
            "Channels 15–22, 462.5500–462.7250 MHz: mobile, repeater and base stations at most 50 W; 20 kHz.",
            "Repeater inputs, 467.5500–467.7250 MHz: same limits as channels 15–22; 20 kHz.",
        )),
        Para("Sources: power, 47 CFR 95.1767; bandwidth, 47 CFR 95.1773; channel list, 47 CFR 95.1763."),
        Tip("On the UV-9G, High is 5 W and Low is 0.5 W. Use Low and Narrow on channels 8–14. "
            "The app's GMRS template does that, and the Checks column warns if a channel doesn't."),
    )),
    Lesson("allowed", "GMRS Rules", "What you may do", (
        Rule("Two-way plain-language voice talk with other GMRS stations and with FRS radios, about "
             "personal or business matters.", "47 CFR 95.1731"),
        Rule("Any channel may be used for emergencies or to help a traveler. Everyone must always "
             "give emergency messages priority, on every channel.", "47 CFR 95.1731"),
        Rule("One-way messages are allowed only to call for help, to warn travelers of road hazards, "
             "or for brief tests.", "47 CFR 95.1731"),
        Rule("Handhelds may send location data or a brief text message to a GMRS or FRS radio "
             "(the UV-9G doesn't do this).", "47 CFR 95.1731"),
    )),
    Lesson("forbidden", "GMRS Rules", "What you may not do", (
        Para("Don't send any of these (47 CFR 95.1733):"),
        Bullets((
            "Messages about anything against federal, state or local law.",
            "False or deceptive messages.",
            "Codes or messages with hidden meanings (10-codes are fine).",
            "Music, whistling, sound effects or anything to entertain.",
            "Ads or offers to sell goods or services.",
            "Political campaign ads (talking about campaign business is fine).",
            "\"Mayday\" or other distress signals, unless you're on a ship, aircraft or vehicle in immediate danger.",
            "Messages to amateur (ham) stations, except emergencies, or to foreign or unauthorized stations.",
            "Continuous transmissions, except for the immediate safety of life or property.",
            "Messages for public address systems.",
        )),
        Rule("No one-way broadcasting beyond the uses allowed above.", "47 CFR 95.1733(b)"),
        Rule("Obscene, indecent or profane language by radio is a federal crime.", "18 U.S.C. 1464"),
        Rule("Never interfere on purpose with anyone's radio communications.", "47 U.S.C. 333"),
    )),
    Lesson("repeaters", "GMRS Rules", "Using repeaters", (
        Rule("Repeaters may transmit on the 462 MHz main channels. Handhelds and mobiles may use the "
             "467 MHz main channels only when talking through a repeater.", "47 CFR 95.1763"),
        Para("Each repeater belongs to a licensee who decides who may use it."),
        Bullets((
            "Ask the owner before using a repeater; many listings on myGMRS say \"permission required\".",
            "Use the tone the owner gives you, and follow their house rules.",
            "Say your own call sign as usual; the repeater doesn't do it for you.",
        )),
    )),
    Lesson("radio", "GMRS Rules", "Your radio's FCC approval", (
        Rule("Every GMRS transmitter must be FCC-certified. A radio can't be certified for GMRS if it "
             "can transmit on frequencies outside the GMRS list (unless certified for that other "
             "service), or if it can work in services that need no certification, such as amateur "
             "radio.", "47 CFR 95.1761"),
        Para("What was found for the UV-9G: a US retailer (BuyTwoWayRadios) lists its FCC ID as "
             "2AJGM-P52UV, \"type accepted for Part 95E\". The FCC grant for 2AJGM-P52UV (3 February "
             "2021, Part 95E for the GMRS frequencies, receive only on 136–174 and 400–520 MHz) names "
             "the model P52UV, not UV-9G, so the match comes from the retailer, not the FCC."),
        Para("To check yours: the FCC ID is on the label under the battery. Look it up in the FCC's "
             "equipment search."),
        Tip("CHIRP's notes say the UV-9G's memory will accept transmit frequencies outside GMRS. "
            "Under a GMRS license that is not allowed, and it would take the radio outside how it was "
            "certified. Keep transmit off on any channel that isn't GMRS; the Checks column warns."),
    )),
    Lesson("florida", "GMRS Rules", "State law (Florida)", (
        Rule("You may not drive wearing a headset or headphones. A headset used with a cell phone or "
             "to talk with a central base is allowed if it covers only one ear.",
             "Florida Statutes 316.304"),
        Head("Radios that can hear police or fire channels, in a car"),
        Rule("It is a first-degree misdemeanor to install or carry, in a motor vehicle or a business, "
             "FM radio receiving equipment set or tuned to receive frequencies the FCC assigned to "
             "police, law enforcement, fire rescue, or the state or its agencies.",
             "Florida Statutes 843.16(1) and (4)"),
        Para("Who the text exempts:"),
        Bullets((
            "Holders of a valid FCC amateur (ham) radio operator or station license: named outright "
            "in 843.16(3)(a).",
            "Emergency and approved crime-watch vehicles, government sites, full-time news outlets, "
            "certified alarm monitoring contractors, off-duty officers and emergency workers going to "
            "and from work, and certain government employees.",
            "A general line in 843.16(1): \u201cnothing herein shall be construed to affect any "
            "radio station licensed by the Federal Communications System\u201d.",
        )),
        Para("What the text does not say: it never mentions GMRS. A GMRS license is an FCC station "
             "license, so the general line in (1) may cover it, but the statute doesn't say so, and "
             "only the amateur license is named as an exemption. That is a question for a lawyer, "
             "not something this app can settle."),
        Tip("This matters for the UV-9G: besides GMRS it can receive 136–174 and 400–520 MHz, where "
            "police and fire channels can be. Until you know you're exempt, don't store police or "
            "fire frequencies in a radio you carry in a vehicle. (Many agencies now use digital or "
            "encrypted radio, which the UV-9G can't decode anyway.)"),
        Para("Florida's texting-while-driving law covers devices for text or data messages "
             "(Florida Statutes 316.305). A voice-only radio like the UV-9G doesn't appear to fit its "
             "definition, but keep your eyes on the road and pull over to change settings."),
    )),
    Lesson("links", "GMRS Rules", "The law and official pages", (
        Head("Federal rules (Code of Federal Regulations, Title 47, Part 95)"),
        Link("Part 95 Subpart E: GMRS (eCFR, official)", ECFR_SUBPART_E),
        Link("Part 95 Subpart A: rules for all personal radio services", _cfr("part-95/subpart-A")),
        Link("95.1705 Licenses, eligibility, who may operate", _cfr("95.1705")),
        Link("95.1731 Permissible uses", _cfr("95.1731")),
        Link("95.1733 Prohibited uses", _cfr("95.1733")),
        Link("95.1743 Minor operators", _cfr("95.1743")),
        Link("95.1751 Station identification", _cfr("95.1751")),
        Link("95.1761 Transmitter certification", _cfr("95.1761")),
        Link("95.1763 Channels", _cfr("95.1763")),
        Link("95.1767 Power limits", _cfr("95.1767")),
        Link("95.1773 Bandwidth", _cfr("95.1773")),
        Head("Federal law (United States Code)"),
        Link("47 U.S.C. 301: license required to transmit", "https://www.law.cornell.edu/uscode/text/47/301"),
        Link("47 U.S.C. 333: no willful interference", "https://www.law.cornell.edu/uscode/text/47/333"),
        Link("18 U.S.C. 1464: no obscene, indecent or profane language", "https://www.law.cornell.edu/uscode/text/18/1464"),
        Head("FCC"),
        Link("FCC GMRS page", "https://www.fcc.gov/wireless/bureau-divisions/mobility-division/general-mobile-radio-service-gmrs",
             "Licensing, fees and FAQs."),
        Link("FCC license search (ULS)", "https://wireless2.fcc.gov/UlsApp/UlsSearch/searchLicense.jsp",
             "Look up your call sign and expiry date."),
        Link("FCC equipment search (FCC ID)", "https://www.fcc.gov/oet/ea/fccid",
             "Check your radio's certification."),
        Head("Florida Statutes"),
        Link("316.304 Wearing of headsets", "https://www.flsenate.gov/Laws/Statutes/2025/316.304"),
        Link("316.305 Wireless communications devices while driving", "https://www.flsenate.gov/Laws/Statutes/2025/316.305"),
        Link("843.16 Radios on police and fire frequencies in vehicles", "https://www.flsenate.gov/Laws/Statutes/2025/843.16"),
        Head("Finding repeaters"),
        Link("myGMRS", "https://mygmrs.com/", "GMRS repeater directory (not official)."),
        Link("RepeaterBook", "https://www.repeaterbook.com/", "Repeater directory (not official)."),
        Try("channels", "Go to Channels"),
    )),
)
