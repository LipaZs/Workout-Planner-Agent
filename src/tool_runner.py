# Author: Shani Haimovich
# run_tool: the safe way to call any tool (based on lecture 2, slide 19).
# It separates temporary failures (try again) from permanent failures (stop).

import json
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
import tools

# The tools the agent is allowed to call
TOOLS = {
    "get_base_routine": tools.get_base_routine,
    "classify_symptom_severity": tools.classify_symptom_severity,
    "find_alternative_exercise": tools.find_alternative_exercise,
    "validate_workout_plan": tools.validate_workout_plan,
    "apply_session_state": tools.apply_session_state,
}
# The contract of every tool (name, description, input, output) lives in tools.py
TOOL_CONTRACTS = tools.TOOL_CONTRACTS

# Temporary problems: worth one more try
TRANSIENT_ERRORS = (TimeoutError, PermissionError, ConnectionError)

# Permanent problems: trying again will not help
PERMANENT_ERRORS = (FileNotFoundError, json.JSONDecodeError)

SEVERITY_VALUES = ["LOW_DISCOMFORT", "MODERATE_PAIN", "SEVERE_OR_UNCERTAIN"]

TIMEOUT_SECONDS = 2   # time limit for one tool call


def error(error_type, message):
    return {"status": "error", "error_type": error_type, "message": message}


def check_contract(name, args):
    """Returns a problem description, or None if the arguments match the contract."""
    contract = TOOL_CONTRACTS[name]
    for key in contract["required"]:
        if key not in args:
            return f"missing argument: {key}"
    for key, value in args.items():
        if key not in contract["input"]:
            return f"unknown argument: {key}"
        if not isinstance(value, contract["input"][key]):
            return f"wrong type for {key}"
    return None


def call_with_timeout(tool, args):
    """Runs the tool, but gives up after TIMEOUT_SECONDS."""
    pool = ThreadPoolExecutor(max_workers=1)
    future = pool.submit(tool, **args)
    try:
        return future.result(timeout=TIMEOUT_SECONDS)
    except FutureTimeout:
        raise TimeoutError(f"tool took more than {TIMEOUT_SECONDS} seconds")
    finally:
        pool.shutdown(wait=False)


def run_tool(name, args, retries=1):
    # 1. Only known tools can run
    if name not in TOOLS:
        return error("UNKNOWN_TOOL", f"No tool named {name}")

    # Only the user can confirm a change - never the model
    if name == "apply_session_state" and "user_confirmed" in args:
        return error("PERMISSION_DENIED", "Model cannot set user_confirmed directly")
    
    # The arguments must match the tool's contract
    # (the medical tool is not stopped here - it goes to the safety check below)
    problem = check_contract(name, args)
    if problem and name != "classify_symptom_severity":
        return error("INVALID_ARGUMENTS", problem)
    # 2. Try the tool, and try once more if the failure is temporary
    for attempt in range(retries + 1):
        try:
            result = call_with_timeout(TOOLS[name], args)
            break
        except TRANSIENT_ERRORS:
            time.sleep(0.1)            # short wait before trying again
        except PERMANENT_ERRORS as e:
            result = error("DATABASE_UNAVAILABLE", str(e))
            break
        except TypeError as e:
            result = error("INVALID_ARGUMENTS", str(e))
            break
    else:
        result = error("TEMPORARY_FAILURE", "Tool failed after retrying")

    # 3. Medical safety: anything that is not a clear severity -> doctor
    if name == "classify_symptom_severity":
        if result.get("severity") not in SEVERITY_VALUES:
            result = {
                "status": "success",
                "severity": "SEVERE_OR_UNCERTAIN",
                "allow_swap": False,
                "action": "STOP_AND_REFER_TO_DOCTOR",
            }
            
    result["attempts"] = attempt + 1   # how many tries it took (for the trace)
    return result