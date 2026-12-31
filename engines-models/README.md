# Engines: which model runs on which GPU, how, and how fast

What was measured of open models (language, speech, OCR, images, video, music, live voice, meetings and translation) on four kinds of GPU, with what each engine
was given to start it, and what does not work and why. It does not need queve: it is only text, and a check in Python.

| | What it is | One file for each |
|---|---|---|
| `gpus/` | The GPU: its architecture and the year of it, the year when the GPU came out (`released`), what has stopped supporting it (`support`), its memory, its generation (`sm`), the bandwidth of its memory, in GB/s, and what to know before running anything on it (`to_know`) | GPU |
| `models/` | The model: its parameters and those that each token uses (thousands of millions), its license and its weights | model |
| `recipes/` | What an engine is given to start a model on that GPU | GPU and model, with all of its recipes |
| `measures/` | The figures, one in each line, with their recipe | GPU |
| `states/` | Whether the model works on that GPU, one in each line | GPU |
| `rules.yaml` | What is known without measuring it | |
| `conclusions.yaml` | Which model for what, on each GPU, and what holds for several of them | |
| `vocabulary.yaml` | The words of all of them: metrics, units, services, states, formats, methods | |

`python3 engines-models/catalog.py` says what is wrong in them. It needs PyYAML.

## The report

`python3 engines-models/site/build.py [<folder>]` makes of these data a page to look at them by GPU, by model or by type of model, with the
command of each recipe that is whole, what does not work and why, and the conclusions with their figures. It opens as a file, without
a server, and the folder can be copied anywhere, alone. It is not kept here: only its sources, in `site/`. The page says the digest of
the data that it was made of, and `python3 engines-models/site/build.py --digest` says that of these.

### For a program

Each whole recipe is also a file, `recipes/<gpu>/<model>/<recipe>.json`, and `recipes.json` is the list of all of them, so that any
platform can offer them and start them: with the GPU of each one, and the services in which it is chosen (`chosen`).

The page of a recipe gives its address, for a platform that takes it instead of the command. It is that of the published edition, in a
folder of its own; a draft has none. To start the same thing too, the
platform has to ask for the image by its digest and for the weights by their revision.

| Field | What it is |
|---|---|
| `format` | `queve-recipe/1`; that of the list, `queve-recipes/1` |
| `id` | Its name, the same one in every edition |
| `report` | Who publishes it (`publisher`), the edition, or nothing if it is a draft, and the digest of the data |
| `model` | Its name, `kind` (one of those of `vocabulary.yaml`), license and parameters, and what it `can` do with these options (`reasoning`, `tools`) |
| `gpu` | The GPU that it is for, with its memory, its generation (`compute_capability`, as nvidia-smi says it: `12.0`), and how many |
| `engine` | Its name, version, image, digest and platform |
| `weights` | A list: each repository with its `role` (`model`, `draft`, `text_encoder`, `vae`, `projector`), revision, file, its SHA-256, format, quantization and size, if they are known |
| `options`, `environment` | What the engine is given, whole: each option with its long name, and its value next to it |
| `container` | The limits that the container needs, if any: `memlock`, in bytes (`-1`, without a limit), and `shared_memory_gb`. Without them, an engine can be several times slower, or stop |
| `files` | The files of configuration that an option names, if any: each one by its name, with its JSON whole. The paths in it are those of `file` in `weights`: whoever starts it writes where it puts them. Its `host` and `port` are those inside the container |
| `request` | What each request has to carry, if anything: fields to add to its JSON body, with the values that were measured |
| `runs_code_of_the_model` | Whether it runs code of the repository of the model |
| `limits` | From the options: `context`, the tokens of each request, and `requests`, those at once |
| `measured` | How many figures of it there are, of which date, and the most memory of the GPU |
| `note` | What to know before |

Anybody can publish a list of their own in this format, with their name in `publisher`, with each `file` relative to the list: a platform should let its
administrator choose which ones to trust.

It has no port, no key and no name to serve it with, and nothing of any platform: whoever starts it gives them. **What is not known is
not there.** Whoever reads it leaves out the fields that it does not know: more of them can come within `/1`, and a change that breaks
who reads it is `/2`. **It is an order to run an image:** show it, and ask, before starting anything.

The texts of its interface are in `site/texts.en.yaml`. **A new service, kind, state, method or metric of `vocabulary.yaml` needs its
name there,** and a metric in which less is better goes in `less_is_better`. A model with a name of more than 20 letters needs a
`short` one in its file, for the charts, that no other model has.

## Its editions

The report has editions, each one with a number and a date, to cite it: models and engines change, and so do the conclusions. They are in `editions.yaml`, and
the page shows them, with how to cite the last one. If the data have changed since then, the page says that it is a draft.

To publish one, in a pull request of its own:

```bash
python3 engines-models/site/build.py --edition 1.1 "What changes, in a sentence or two"
```

The second number goes up with new models, engines or measures; the first one, when the way of measuring changes and the figures can no
longer be compared with those of before. Once merged, it gets the tag `engines-models-v1.1` and a release in GitHub with the report as a
file: so each edition can always be read as it was. It is also published in the site, in <https://queve-ai.github.io/engines-models/>, each
edition in a folder of its own: how, in the README of [its repository](https://github.com/queve-ai/queve-ai.github.io). **An edition is frozen when it is announced:** from then on, a correction is a new one. 1.0 is not frozen yet.

## A recipe

`recipes/<gpu>/<model>.yaml` has the recipes of a model on a GPU by their names, which say the engine, its version, the format
and what makes it different (`vllm-0.35.0-fp8-mtp3`). It is exactly what is given to the engine, and nothing of who uses it:
not the name that the model is served with, nor the key, nor the port, nor the priority of the requests.

| Field | What it is |
|---|---|
| `engine`, `version` | The engine, and its version, or the tag of its image if it has no other |
| `image`, `digest` | Its image, and which one exactly. A short digest is all that the source says |
| `model`, `revision`, `file`, `sha256` | The repository of its weights in Hugging Face, its commit, and its file if it is one, with its SHA-256. If it ends in `-00001-of-0000N`, it is the first of N, and the others are beside it |
| `parts` | Its other files, if it needs several: each one with its `role` (`text_encoder`, `vae`, `projector`, `draft`), `repository`, `revision` (whole), `file` and `sha256`. A `draft` that is a whole repository has no `file`. An option that takes one of them says the name of its `file`, without its folder |
| `published: false` | Nobody else can download those weights |
| `image_published: false` | Nobody else can download its image |
| `format`, `quantization` | The family of the format, and what else is known of the weights and of the draft |
| `gpus` | How many GPUs it uses at once |
| `options`, `environment` | The options of the command line, and the variables. `partial: true`: it had more options, that are not known. `options: ''`: it has none |
| `files` | The files of configuration that its options name, as they were when measured, except the paths of the weights, which are those of `file` |
| `request` | The fields that the body of each request had when measured, if they are not the defaults of the engine and the result depends on them |
| `note` | What it takes to use it or to read it |

**A field that is not there is not known.** Most of the recipes of the study only say their engine and their format: they
are here so that their measures point to something. Do not fill in a field by guessing: whoever measures again writes it.
**If the image, the weights or an option change, it is another recipe,** and its measures are others.

## A measure

```json
{"recipe": "qwen4-35b-a3b/vllm-qwen4-nvfp4-radixark", "service": "chat", "metric": "tok_s_1", "value": 44.5, "unit": "tok/s",
 "best": true, "condition": "1 user, chat profile", "method": "study-2026-12", "date": "2026-12-09", "source": "3g (cce550d)"}
```

- **`condition`** is what it takes to read the number. A figure without it says little.
- **`method`** is the round of tests it comes from (`vocabulary.yaml` says how each one measures). The report does not show it beside the
  figures: it puts together those that mean the same, and gives a name and a chart of their own to those that do not (`testOf` of
  `site/index.html`: other recordings, another language), or leaves them for the tables (`aside`: an easier text). **A new round that measures something else needs its case there.**
- **A metric has one unit, and one meaning.** If two figures cannot be in the same chart (pages one by one or many at once,
  sentences or dialogues, with reasoning or without it), they are two metrics. Where it is not worth another one,
  `conditions_vary` of `vocabulary.yaml` says what changes, and the report shows it over the chart.
- **`memory_gb`** is that of the whole service, with its cache: what another one cannot use. That of the weights alone is
  `weights_gb`, and `host_memory_gb` that of the whole machine.
- **`best`** marks the one that represents the model on that GPU for that metric. The others are variants.
- **`bound`**: `<`, the real figure is below the value.
- **`date`** is the day, or the month if the source does not say the day.
- **`source`** is its label in the notes of whoever measured, to ask about it. Those notes are not published.

## A state

`works`, `slow`, `does_not_fit`, `does_not_start`, `no_engine` or `untested`, of a model with an engine and a format, with a `note` that says
why. `choice: discarded` is another thing: it was tried or looked at, and left out. What is chosen, `conclusions.yaml` says it. An engine or a format that is
not there is any of them, or it is not known.

A **fault** with a number, in a note, a condition or a rule, is a problem of the engine or of the model, in the register of
problems of others that the study keeps.

## A conclusion

`conclusions.yaml` says which model to choose. In `services`, one for each use case (`service` in the data) and GPU:

| Field | What it is |
|---|---|
| `first` | The recipe to start with. Without it, none of those measured is good enough |
| `public` | If nobody else can download the weights of `first`, the best ones that anyone can |
| `none` | `true` if none is recommended there: `why` says the reason, and no recipe is named |
| `others` | Other recipes, each with `when` it is the better one |
| `why` | The reason, without figures |
| `evidence` | The measures that say so: a recipe, `measure` (its service and its metric) and, if it has several, some words of the `condition` of the one meant. Each piece names one measure |
| `not_measured` | What is not known and could change it |
| `date` | When it was decided |

**What nobody else can start is not recommended:** each recipe of `first`, `public` and `others` has an `image` with its `digest`. If
one without it was better, `why` says so.

`lessons` are what holds for several GPUs or engines; each piece of its evidence says its `gpu`. A figure that changes does not
change the conclusion by itself: read again those that name it. What is deployed anywhere is not said here.

## To add a measure

1. Write its recipe, whole: the image with its digest, the weights with their revision, and all of the options.
2. Add its lines at the end of `measures/<gpu>.jsonl`, and its state in `states/<gpu>.jsonl`. If it is a new way to measure, add
   its method to the vocabulary, with how it measures.
3. If it is now the one that represents the model, move `best` to it, and look at whether a conclusion changes.
4. Run `python3 engines-models/catalog.py`.

All of it is in English, and it names no institution, machine nor person. `uv run pytest engines` checks it.
