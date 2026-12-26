from lekhaguard.contracts import Result
from lekhaguard.data import save
from lekhaguard.experiment import ROOT, Config

for model in (Result, Config):
    save(
        ROOT / f"packages/contracts/{model.__name__}.v2.json", model.model_json_schema()
    )
