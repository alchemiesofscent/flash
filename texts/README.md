# Source texts

The Greek in `docs/data/` comes from these two files of the Perseus Digital
Library, taken from
[PerseusDL/canonical-greekLit](https://github.com/PerseusDL/canonical-greekLit)
at commit `7d430e754771db61a4ae6dc3e79965bf937623e9` (19 December 2026).

| File | Work | Printed edition named in the file |
|---|---|---|
| `tlg0059.tlg004.perseus-grc2.xml` | Plato, *Phaedo* | Burnet, *Platonis Opera* I (Oxford) |
| `tlg0086.tlg035.perseus-grc2.xml` | Aristotle, *Politics* | Ross, *Aristotelis Politica* (Oxford 1957) |

Both are available under a Creative Commons Attribution-ShareAlike 4.0
licence (CC BY-SA 4.0), as stated in each file's header. The example
sentences in `docs/data/*.json` are taken from them and carry the same
licence.

The vocabulary lists, levels, definitions and translations were built in
March 2026. On 24 December 2026 `scripts/resource_contexts.py` replaced
every example sentence with the same passage from these files and left the
rest unchanged. The Perseus *Politics* differs from the earlier text by a
word or two in about one example in six; the English translations were
made from the earlier wording. Eighty-seven *Politics* examples had no
counterpart here and were removed, which leaves 31 words without an
example sentence.

`scripts/build_vocab.py` has not been run on these files. Their layout
differs from the files it was written for, so check its section
references before using it to rebuild a work from scratch.
