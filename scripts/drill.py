"""Exercise the real alarm health predicate with synthetic responses, completely offline."""
import json
import sys
from pathlib import Path
from monitor import healthy

stage, failure = sys.argv[1:]
if stage not in ("dev", "staging", "prod") or failure not in ("none", "dev", "staging", "prod"):
    raise SystemExit("Invalid drill settings")
name = "ismail-" + stage
topic = "arn:aws:sns:us-east-1:123456789012:" + name + "-alerts"
alarm = dict(StateValue="ALARM" if stage == failure else "OK",
             ActionsEnabled=True, AlarmActions=[topic], OKActions=[topic],
             Namespace="AWS/Lambda", MetricName="Errors", Threshold=1, Period=300,
             Statistic="Sum", EvaluationPeriods=1, ComparisonOperator="GreaterThanOrEqualToThreshold",
             TreatMissingData="notBreaching", Dimensions=[{"Name":"FunctionName","Value":name}])
revision = json.loads(Path("module.lock.json").read_text())["commit"]
print(f"SIMULATION | {stage} | module {revision} | {alarm['StateValue']}")
if not healthy(alarm, topic, name):
    raise SystemExit(f"Simulated {stage} alarm failed. Promotion stopped.")
