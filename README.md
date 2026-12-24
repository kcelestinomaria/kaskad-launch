<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/media/wordmark-dark.svg">
    <img src="docs/media/wordmark.svg" alt="KASKAD" width="340">
  </picture>
</h1>

<p align="center">See what the internet stands on.</p>

<p align="center">
  <a href="docs/media/kaskad.mp4"><img src="docs/media/preview.webp" alt="KASKAD in use: 1,023 products fall from one component, a globe drawn in ink, a graph of one break-in. Select to play the film with sound." width="100%"></a>
</p>

<p align="center">
  <a href="docs/media/kaskad.mp4">Watch the film (86 seconds)</a> &nbsp;·&nbsp; <a href="#start">Start</a> &nbsp;·&nbsp; <a href="#what-you-can-do">What you can do</a> &nbsp;·&nbsp; <a href="CONTRIBUTING.md">Contribute</a>
</p>

In December 2021, attackers found a way into Log4j, a small piece of free software most people had never heard of. At least 1,023 products contained it. The list was public, but it was a table a thousand rows long.

KASKAD turns records like that into something you can see and question. It reads 18 public sources on attacks, software flaws and official warnings, joins them into one graph, and tells you in plain words what is happening, who relies on what, and how each fact is known.

You do not need a security background. You do not need a paid key. It runs on your own computer without an account; on kaskad.cc, an email address is needed only to save investigations and reports.

## Start

You need [Docker](https://docs.docker.com/get-docker/).

```sh
git clone https://github.com/kcelestinomaria/kaskad-launch.git
cd kaskad-launch
docker compose up
```

Open <http://localhost:8080>. A stored copy of the data loads first, so there is something to see straight away. The first live update then runs in the background and takes about four minutes.

## What you can do

**Ask a plain question.** "What if Log4j is compromised?" "What is happening in Japan?" The answer comes from fixed rules and stored records, so asking twice gives the same answer. Every sentence links to its source.

![The Log4j scenario: 1,023 products fall from one component and gather at 181 makers](docs/media/scenario.webp)

**See your part of the world.** The globe opens on your country. The heavier the lines, the more incidents are on record there.

![The globe with the United States selected](docs/media/world.webp)

**Follow a link to its evidence.** Select any line in the graph to read who said it, when, and how far to trust it.

![A graph of one break-in and the countries and sectors it reached](docs/media/graph.webp)

**Check the software you use.** Search for a product and see which of its flaws attackers already use.

![Known flaws in Cisco products by severity and likelihood](docs/media/exposure.webp)

**Take something away and watch what falls.** Scenarios follow recorded dependencies outward and say what they assume and what they cannot know.

![An invented cloud region fails and nine services further down are affected](docs/media/cloud.webp)

**Hand over a report.** Collect records in an investigation, then print the result or export Markdown, JSON or STIX 2.1.

![A report, laid out like a printed page](docs/media/report.webp)

## How to read the lines

One rule runs through the whole product. The line under a sentence, between two records or in a drawing tells you how the thing is known.

| | |
| --- | --- |
| ![solid](docs/media/observed.svg) | **Observed.** Recorded directly by an official or technical source |
| ![dashed](docs/media/reported.svg) | **Reported.** Stated by researchers or the press |
| ![dotted](docs/media/inferred.svg) | **Inferred.** Worked out from text or a pattern, and may be wrong |
| ![double](docs/media/hypothetical.svg) | **Hypothetical.** Part of a thought experiment |

## Who it is for

- **Journalists and researchers** who need the source behind a claim.
- **People who run a small organisation's computers** and want to know which updates cannot wait.
- **Teachers and students** who want to show how much rests on how little.
- **Analysts** who want a graph they can query, extend and export.

## What it will not do

KASKAD never scans or probes anything and holds no exploit code. It cannot tell you whether you have been attacked. The open incident record it uses ends in April 2024, and the gap is marked on the timeline. The cloud region in Scenarios is invented and labelled as such. The rest is in [known limitations](docs/KNOWN_LIMITATIONS.md).

## Under the hood

PostgreSQL, FastAPI and a small worker on one side. React, MapLibre, Cytoscape and a hand-written canvas on the other. No map tiles are fetched, so nobody learns what you look at. A language model is optional, and any sentence it cannot support with a stored document is removed.

[Architecture](docs/architecture.md) · [Data model](docs/data-model.md) · [Sources and ingestion](docs/ingestion.md) · [API](docs/api.md) · [Security](docs/security.md) · [Decisions](docs/ARCHITECTURE_DECISIONS.md) · [Status](docs/IMPLEMENTATION_STATUS.md)

## Contribute

The most useful thing you can add is your country's security agency. If it publishes an RSS or Atom feed, that takes [one entry in one list](docs/ingestion.md#add-a-national-agency). Translations, corrections to records and design work are just as welcome. Start with [CONTRIBUTING.md](CONTRIBUTING.md).

## Licence

The code is under [Apache 2.0](LICENSE). The data keeps its publishers' terms, listed in [docs/ingestion.md](docs/ingestion.md) and on the Sources page. This product uses the NVD API but is not endorsed or certified by the NVD. ATT&CK is © The MITRE Corporation.
