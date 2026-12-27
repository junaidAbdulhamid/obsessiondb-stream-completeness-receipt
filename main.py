"""Coverage receipt for declared contiguous synthetic event sequences."""
import argparse
import json
import sys

def require(ok,message):
    if not ok: raise ValueError(message)

def obj(o,keys,label):
    require(isinstance(o,dict) and set(o)==set(keys),f"invalid {label}")

def seq(v,label):
    require(isinstance(v,list),f"{label} must be list")
    return v

def identifier(v,label):
    require(isinstance(v,str) and bool(v.strip()) and v==v.strip(),f"invalid {label}")
    return v

def offset(v):
    require(type(v) is int and 0<=v<=2**63-1,"offset must be nonnegative signed-64-bit integer")
    return v

def strict_object(pairs):
    out={}
    for k,v in pairs:
        require(k not in out,f"duplicate JSON key: {k}")
        out[k]=v
    return out

def receipt(doc):
    obj(doc,["windows","observations"],"root")
    windows={}
    for w in seq(doc["windows"],"windows"):
        obj(w,["partition","start","end"],"window")
        key=identifier(w["partition"],"partition")
        require(key not in windows,"duplicate partition window")
        start,end=offset(w["start"]),offset(w["end"])
        require(start<=end,"reversed window")
        windows[key]={"start":start,"end":end,"prefix":0,"suffix":0,"values":{},"duplicates":0}
    require(bool(windows),"no windows")
    for event in seq(doc["observations"],"observations"):
        obj(event,["partition","offset","event_token"],"observation")
        partition=identifier(event["partition"],"partition")
        require(partition in windows,"unknown partition")
        n=offset(event["offset"])
        token=identifier(event["event_token"],"event token")
        w=windows[partition]
        if n<w["start"]: w["prefix"]+=1
        elif n>w["end"]: w["suffix"]+=1
        else:
            tokens=w["values"].setdefault(n,set())
            if token in tokens: w["duplicates"]+=1
            else: tokens.add(token)
    rows=[]
    for name,w in windows.items():
        # Compute compact missing intervals; runtime depends on observed offsets, not span.
        gap_start=w["start"]
        gaps=[]
        conflict=[]
        for n in sorted(w["values"]):
            if n>gap_start: gaps.append([gap_start,n-1])
            gap_start=n+1
            if len(w["values"][n])>1: conflict.append(n)
        if gap_start<=w["end"]: gaps.append([gap_start,w["end"]])
        required=w["end"]-w["start"]+1
        rows.append({"partition":name, "status":"HOLD" if gaps or conflict else "READY",
                     "required_offsets":required, "observed_offsets":len(w["values"]),
                     "missing_offsets":required-len(w["values"]), "missing_ranges":gaps,
                     "conflicting_offsets":conflict,"duplicate_rows":w["duplicates"],
                     "before_window_rows":w["prefix"],"after_window_rows":w["suffix"]})
    ready=sum(r["status"]=="READY" for r in rows)
    return {"status":"READY" if ready==len(rows) else "HOLD","ready_partitions":ready,
            "required_partitions":len(rows),"partitions":rows}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture")
    args=parser.parse_args()
    try:
        with open(args.fixture,encoding="utf-8") as f:
            report=receipt(json.load(f,object_pairs_hook=strict_object))
    except (OSError,ValueError,RecursionError) as e:
        print(f"invalid input: {e}",file=sys.stderr)
        return 2
    print(json.dumps(report,indent=2))
    return 0 if report["status"]=="READY" else 1

if __name__=="__main__":sys.exit(main())
