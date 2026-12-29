# queve

Open AI models on your own GPUs: which one to run on each GPU, how to start it, and what to expect of it.

queve is a platform of AI services for organizations that run their own machines. **It is being opened piece by piece,** each one
when it is ready for others to use. What is here today:

| Folder | What it is |
|---|---|
| [`engines-models/`](engines-models/README.md) | What we measured of open models on four kinds of GPU: the exact command of each one, its speed and quality, what does not work and why, and which model to choose for each use. With a report to look at it in a browser |
| [`images/`](images/README.md) | The Docker images that some of those models need and nobody else publishes |

## See the report

With [uv](https://docs.astral.sh/uv/):

```bash
uv run python engines-models/site/build.py report
```

Then open `report/index.html`. It needs no server and asks nothing of any site.

To install a whole platform with models, users and budgets, see [queve-nano](https://github.com/queve-ai/queve-nano).

## Contribute

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[Apache 2.0](LICENSE). Each model and each engine has its own license: `engines-models/models/` says that of each model.
