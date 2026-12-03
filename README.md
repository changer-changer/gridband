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

The second command reproduces the **legacy** synthetic rounds used in the video. Exact copies share an allocation, but the legacy reward can favor misreported quantiles. Run `python3 core/check_fixed_slot.py` to reproduce that counterexample and verify the alternative [fixed-slot payment](core/FIXED_SLOT.md): conditional on a frozen roster and range, truthful quantiles maximize expected payment for a risk-neutral slot. The fixed-slot rule is an offline calculation, not a claim about Sybil resistance or a Bittensor emission allocation.

| Inspect | What it answers |
|---|---|
| [Benchmark and data license](data/README.md) | Where did the load readings come from? Was future demand hidden before forecast issuance? |
| [Signed protocol](network/README.md) | What binds a forecast to one participant, recipient and round? |
| [Interactive replay](demo/index.html) | What did the forecast interval look like before revealing measured demand? |
| [Predeclared multi-site comparison](evaluation/README.md) | Did skill weighting help? In 10,439 paired hours it beat uniform averaging on seven of ten scorable sites, tied on one and lost on two. Only four site-wise intervals excluded zero; one of those sites had suspiciously repeated meter readings. |
| [Evaluation design](EXPERIMENT.md) | When would competing miners add value over one strong model or a simple average? |
| [Product proposal](PROPOSAL.md) | Who needs the feed, and which claims require further evidence? |
| [Independent mock review](REVIEW.md) | What failed technical, scientific, commercial and presentation scrutiny, and what evidence would change the verdict? |

## Entry provenance

GridBand was initiated for the 2026 Bittensor Global Hackathon, Build a Subnet track. The meter data predate the event and are attributed separately. The Bittensor SDK is an upstream dependency, not an original project contribution. AI tools assisted project development.
