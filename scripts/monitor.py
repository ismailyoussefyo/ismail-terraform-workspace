"""Read-only smoke test of the expected AWS account, alarm and Lambda."""
import json
import os
import subprocess
import time


def aws(*args):
    return json.loads(subprocess.check_output(["aws", *args, "--output", "json"]))


def healthy(a, topic, function):
    return (a.get("StateValue") == "OK" and a.get("ActionsEnabled") is True
            and a.get("AlarmActions") == [topic] and a.get("OKActions") == [topic]
            and a.get("Namespace") == "AWS/Lambda" and a.get("MetricName") == "Errors"
            and a.get("Dimensions") == [{"Name": "FunctionName", "Value": function}]
            and a.get("Threshold") == 1 and a.get("Period") == 300
            and a.get("Statistic") == "Sum" and a.get("EvaluationPeriods") == 1
            and a.get("ComparisonOperator") == "GreaterThanOrEqualToThreshold"
            and a.get("TreatMissingData") == "notBreaching")


if __name__ == "__main__":
    stage = os.environ["STAGE"]
    if stage not in ("dev", "staging", "prod"):
        raise SystemExit("Invalid environment")
    function = "ismail-" + stage
    account = aws("sts", "get-caller-identity")["Account"]
    topic = os.environ["TOPIC_ARN"]
    if account != os.environ["ACCOUNT_ID"] or topic != f"arn:aws:sns:us-east-1:{account}:{function}-alerts":
        raise SystemExit("Wrong account or topic")
    if aws("lambda", "get-function-configuration", "--function-name", function,
           "--query", "State") != "Active":
        raise SystemExit("Lambda is not active")
    for _ in range(24):
        alarms = aws("cloudwatch", "describe-alarms", "--alarm-names",
                     function + "-errors")["MetricAlarms"]
        if len(alarms) == 1 and healthy(alarms[0], topic, function):
            print("Account, Lambda state, alarm configuration and OK state verified.")
            break
        time.sleep(15)
    else:
        raise SystemExit("Alarm missing, unhealthy or misconfigured")
