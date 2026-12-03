# GridBand

**Day-ahead electricity demand forecasts with a public scoring record.**

At midnight, an energy analyst needs to decide how much demand to plan for tomorrow. A single estimate hides the difference between a typical hour and a costly shortfall. GridBand asks competing forecasters for lower, median and upper estimates before delivery, and scores them once the meter reading is known.

## Try the evidence

From this directory, with Python 3:

```sh
python3 data/benchmark.py
python3 core/replay.py
python3 -m unittest discover -s core -p 'test_*.py' -v
```

The first command scores two simple forecasts on 744 measured hours at one warehouse. The weekly seasonal forecast reduced mean quantile loss from 2.127324 to 1.424128 kWh compared with calibrated persistence, yet its nominal 80% interval covered only 63.31% of hours. Better average forecasts did **not** imply better coverage. These figures compare baselines, not miners.

The second command isolates the incentive mechanism on three synthetic rounds. Compare the original forecaster and its exact copy: together they receive one allocation, not two. Compare both against persistence: neither receives a positive reward for an hour when persistence has zero error. Similar-but-not-identical predictions and common ownership remain separate issues.

| Inspect | What it answers |
|---|---|
| [Benchmark and data license](data/README.md) | Where did the load readings come from? Was future demand hidden before forecast issuance? |
| [Signed protocol](network/README.md) | What binds a forecast to one participant, recipient and round? |
| [Interactive replay](demo/index.html) | What did the forecast interval look like before revealing measured demand? |
| [Predeclared multi-site comparison](evaluation/README.md) | Did skill weighting help? In 10,439 paired hours it beat uniform averaging on seven of ten scorable sites, tied on one and lost on two. Only four site-wise intervals excluded zero; one of those sites had suspiciously repeated meter readings. |
| [Evaluation design](EXPERIMENT.md) | When would competing miners add value over one strong model or a simple average? |
| [Product proposal](PROPOSAL.md) | Who needs the feed, and which claims require further evidence? |

## Entry provenance

GridBand was initiated for the 2026 Bittensor Global Hackathon, Build a Subnet track. The meter data predate the event and are attributed separately. The Bittensor SDK is an upstream dependency, not an original project contribution. AI tools assisted project development.
