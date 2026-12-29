import json
from pathlib import Path
from run import conn


def snap(name):
    query = """print(JSON.stringify({time:Date.now(),tasks:db.Task.find({},
        {name:1,status:1,syncStatus:1,"attrs.syncProgress":1}).toArray()}))"""
    raw = conn("mongo", "mongosh tapdata --quiet --eval '" + query + "'")
    data = json.loads(raw)
    Path("evidence", name + ".json").write_text(raw)
    return data
