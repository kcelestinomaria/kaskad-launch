# Known limitations

**Data**

- The open incident record ends in April 2024. EuRepoC's newer edition forbids commercial use, so it is not bundled. The timeline marks the stretch from then until the first press report KASKAD holds.
- EuRepoC favours politically relevant cases. More incidents in one country can mean more reporting, not more attacks.
- Countries in press reports are matched from words in the opening sentence. They are marked as inferred and can be wrong or missing.
- National warnings come from Canada, the EU, France, Germany, Japan, the Netherlands, Sweden, the United Kingdom and the United States. Other countries have incidents and flaws but no local agency feed.
- Several warnings are in the agency's own language. KASKAD does not translate.
- Some headlines from the CERT-SE letter are rebuilt from the article's web address, and say so.
- Real dependencies come almost only from the Log4j record of 2021 and 2022. Cloud and telecom dependencies are rarely published, so those scenarios use an invented region.

**Product**

- The interface is in English.
- Accounts need Neon Auth, so a self-hosted copy has none. No roles or shared investigations. No connectors to MISP or OpenCTI, and no import of your own inventory.
- Questions are matched by rules, so unusual wording can fall back to a text search.
- The graph holds 500 records and 1,500 links. At that size, on a machine without a graphics card, panning ran at about 20 frames a second.
- The globe took about 7 seconds to finish on the same machine. The headline appeared in 1 to 2 seconds. It has not been measured on a graphics card.
- The optional model path is tested against a stand-in server, not against a real model.
- Tested in Chrome only. Firefox, Safari and real phones have not been tried.
