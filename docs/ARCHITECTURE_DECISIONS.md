# Architecture decisions

1. **PostgreSQL for the graph.** Traversals are at most a few steps and answer well under two seconds. A graph database would add a service without a benefit.
2. **A rules engine first, a model second.** The product must be useful and repeatable without a model. The model can only rephrase what the lookups return.
3. **Certainty is separate from confidence.** A single score would let a confident guess look like an observation.
4. **One line grammar.** Certainty is drawn as solid, dashed, dotted or double everywhere. It works without colour and in print.
5. **An engraved globe instead of map tiles.** Incidents are known by country, so the map shows countries and nothing finer. It also means no outside map service.
6. **Position by type in the graph.** Force layouts look different every time and suggest closeness that is not in the data.
7. **Workspaces by key.** This gives private work without accounts. The cost is that a lost key is lost work. Where `KASKAD_AUTH_URL` is set, as on kaskad.cc, an account takes the key's place.
8. **The reader's country comes from the clock.** The time zone is enough for a starting view. Nothing is looked up online, and it can be changed.
9. **Press reports are not merged.** A wrong merge hides a disagreement. An inferred link shows it.
10. **A stored dataset in the repository.** A new installation is useful before its first update. It leaves out press text.
