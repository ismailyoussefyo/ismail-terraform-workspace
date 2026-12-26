"""Exercise the real alarm health predicate with synthetic responses, completely offline."""
from check_module import verify
import sys
from monitor import healthy

stage, failure, step = sys.argv[1:]
if step not in ("apply", "health"):
    raise SystemExit("Invalid failure step")
if stage not in ("dev", "staging", "prod") or failure not in ("none", "dev", "staging", "prod"):
    raise SystemExit("Invalid drill settings")
name = "ismail-" + stage
topic = "arn:aws:sns:us-east-1:123456789012:" + name + "-alerts"
if stage == failure and step == "apply":
    raise SystemExit(f"Simulated {stage} apply failed. Promotion stopped.")
print(f"Simulated {stage} apply succeeded.")
alarm = dict(StateValue="ALARM" if stage == failure and step == "health" else "OK",
             ActionsEnabled=True, AlarmActions=[topic], OKActions=[topic],
             Namespace="AWS/Lambda", MetricName="Errors", Threshold=1, Period=300,
             Statistic="Sum", EvaluationPeriods=1, ComparisonOperator="GreaterThanOrEqualToThreshold",
             TreatMissingData="notBreaching", Dimensions=[{"Name":"FunctionName","Value":name}])
revision = verify()
print(f"SIMULATION | {stage} | module {revision} | {alarm['StateValue']}")
if not healthy(alarm, topic, name):
    raise SystemExit(f"Simulated {stage} alarm failed. Promotion stopped.")
