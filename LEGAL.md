# Legal information

What Plot Scout uses, on what terms, and what it isn't. This describes the project and isn't legal advice. Checked on 1 January 2027.

## Sale prices

Source: Rejestr Cen Nieruchomości (Property Price Register), [geoportal.gov.pl](https://www.geoportal.gov.pl/pl/dane/rejestr-cen-nieruchomosci-rcn/), run by Poland's county offices and the Head Office of Geodesy and Cartography (GUGiK).

- The register has been free of charge since 13 February 2026, under art. 40a(2)(1)(k) of the Geodetic and Cartographic Law, added by [Dz.U. 2025 poz. 1542](https://api.sejm.gov.pl/eli/acts/DU/2025/1542/text.pdf).
- No licence is issued for data in that group: art. 40c(5) of the same law ([Dz.U. 2026 poz. 1389](https://api.sejm.gov.pl/eli/acts/DU/2026/1389/text.pdf)).
- Anyone who publishes work based on it must name the source: art. 40c(3), and the [geoportal terms](https://www.geoportal.gov.pl/pl/o-geoportalu/regulamin/).

If you publish results made with Plot Scout, use a credit like this one, with the date of your download:

> Source: Rejestr Cen Nieruchomości, geoportal.gov.pl, read on 1 January 2027. Processed with Plot Scout.

Plot Scout changes the data: it removes most transactions and combines parcels sold together. Errors may be its own, not the register's. The offices that run the register don't endorse it.

## Parcels

Parcel positions and areas come from GUGiK's [ULDK service](https://uldk.gugik.gov.pl/). Parcel identifiers and geometry are in the same free group: art. 40a(2)(1)(i).

## Not a valuation

Plot Scout compares a plot with recorded sales and shows a statistical range. It doesn't determine a property's value, and its output isn't an appraisal (*operat szacunkowy*). In Poland, determining property value is reserved for licensed appraisers (*rzeczoznawca majątkowy*): art. 174 and 198 of the Real Estate Management Act ([Dz.U. 2026 poz. 399](https://api.sejm.gov.pl/eli/acts/DU/2026/399/text.pdf)). Don't present its output as a valuation or use it where the law or a bank requires one.

## Personal data

- The program keeps parcel numbers, prices and dates in a database on your computer. It discards notaries' names, deed numbers and addresses.
- Listings, sellers' e-mail addresses and messages you save stay in that database until you delete it. The AI provider you connect also sees what its tools return and what you paste.
- Looking up a parcel sends its number to GUGiK.
- If you use the program for anything beyond a private purchase, or publish its output, data protection law (GDPR) may apply to you.

## The public page

[The page](https://makasz.github.io/plot-scout/) is free and non-commercial. It shows sales from the three years before the download, with date, price, area, zoning, commune and a position rounded to 100 m. It has no names, addresses or parcel numbers. Because a sale could still be matched to a parcel in the official register, the records are handled as if they were personal data. The [privacy notice](https://makasz.github.io/plot-scout/privacy.html) ([po polsku](https://makasz.github.io/plot-scout/privacy-pl.html)) gives the legal basis, the contact and the right to object.

## Listing sites

Plot Scout doesn't download anything from listing sites. It stores the link, title, price, area, zoning, parcel number and seller's address that you or your assistant enter. Each site's own terms still apply to you. [Otodom's](https://www.otodom.pl/regulamin/pl/), for example, prohibit using its content without the rights holders' written consent, and collecting its data to share with others.

## Software

- Plot Scout's code: [MIT](LICENSE), which also excludes warranty and liability. The licence covers the code, not the register's data.
- [MCP Python SDK](https://pypi.org/project/mcp/) (optional, installed separately): MIT.
- [Leaflet](https://leafletjs.com) (web page only): BSD-2-Clause.
- Map on the web page: © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), under the [tile usage policy](https://operations.osmfoundation.org/policies/tiles/).

Product and company names belong to their owners and are used only to say what Plot Scout works with.
