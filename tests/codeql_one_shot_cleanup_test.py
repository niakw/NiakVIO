#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import io
from pathlib import Path
from urllib.error import HTTPError

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/"scripts/delete_stale_codeql_one_shot_configurations.py"
spec=importlib.util.spec_from_file_location("cleanup",SOURCE)
assert spec and spec.loader
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

sha="a"*40
current_key=mod.MAINTAINED_KEY
stale_key=mod.STALE_ONE_SHOT_KEY

def analysis(category, *, key=current_key, commit=sha, analysis_id=1, deletable=False):
    return {
        "id":analysis_id,
        "commit_sha":commit,
        "analysis_key":key,
        "category":category,
        "deletable":deletable,
        "tool":{"name":"CodeQL"},
    }

maintained=[
    analysis("/language:actions"),
    analysis("/language:python"),
    analysis("/language:javascript-typescript/scope:core"),
    analysis("/language:javascript-typescript/scope:active-providers"),
    analysis("/language:javascript-typescript/scope:provider-bases"),
]
assert mod.replacement_complete(maintained,sha)
for index in range(len(maintained)):
    assert not mod.replacement_complete(maintained[:index]+maintained[index+1:],sha)
assert not mod.replacement_complete(
    maintained+[analysis("/language:javascript-typescript/scope:active-providers",commit="b"*40)],
    "b"*40,
)

rows=[
    analysis("/language:javascript-typescript/one-shot/shard:providers-0-f",
             key=stale_key,analysis_id=10,deletable=True),
    analysis("/language:javascript-typescript/one-shot/shard:provider-bases-g-l",
             key=stale_key,analysis_id=11,deletable=True),
    analysis("/language:javascript-typescript/scope:active-providers",
             key=current_key,analysis_id=12,deletable=True),
    analysis("/language:javascript-typescript/other",
             key=stale_key,analysis_id=13,deletable=True),
]
stale=mod.stale_one_shot_categories(rows)
assert set(stale)=={
    "/language:javascript-typescript/one-shot/shard:providers-0-f",
    "/language:javascript-typescript/one-shot/shard:provider-bases-g-l",
}
assert all(len(value)==1 for value in stale.values())

alerts=[
    {
        "number":1,
        "tool":{"name":"CodeQL"},
        "most_recent_instance":{
            "analysis_key":current_key,
            "commit_sha":sha,
            "category":"/language:javascript-typescript/scope:core",
        },
    },
    {
        "number":2,
        "tool":{"name":"CodeQL"},
        "most_recent_instance":{
            "analysis_key":current_key,
            "commit_sha":"b"*40,
            "category":"/language:javascript-typescript/scope:active-providers",
        },
    },
    {
        "number":3,
        "tool":{"name":"CodeQL"},
        "most_recent_instance":{
            "analysis_key":stale_key,
            "commit_sha":sha,
            "category":"/language:javascript-typescript/one-shot/shard:providers-0-f",
        },
    },
]
original=mod.guard.read_pages
try:
    mod.guard.read_pages=lambda *args,**kwargs: alerts
    current=mod.current_maintained_open_alerts(sha)
    assert [row["number"] for row in current]==[1]
    remaining=mod.remaining_stale_alerts()
    assert [row["number"] for row in remaining]==[3]
finally:
    mod.guard.read_pages=original

# Several deletable analyses can share one stale category. The first DELETE
# may remove the older rows through GitHub's confirm chain; later direct ids
# then answer 404 and must count as already deleted.
multi_category="/language:javascript-typescript/one-shot"
multi_rows=[
    analysis(multi_category,key=stale_key,analysis_id=31,deletable=True),
    analysis(multi_category,key=stale_key,analysis_id=32,deletable=True),
    analysis(multi_category,key=stale_key,analysis_id=33,deletable=True),
]
multi_calls=[]
def multi_api(path,method="GET",body=None):
    multi_calls.append((path,method))
    assert method=="DELETE"
    if path.endswith("/analyses/33"):
        return {"confirm_delete_url":"https://api.github.com/repos/niakw/NiakVIO/code-scanning/analyses/32?confirm_delete=true"}
    if path.endswith("/analyses/32?confirm_delete=true"):
        return {"confirm_delete_url":"https://api.github.com/repos/niakw/NiakVIO/code-scanning/analyses/31?confirm_delete=true"}
    if path.endswith("/analyses/31?confirm_delete=true"):
        return {}
    if path.endswith("/analyses/32") or path.endswith("/analyses/31"):
        raise HTTPError("https://api.github.com/"+path,404,"Not Found",{},None)
    raise AssertionError(path)
original_api=mod.guard.api
try:
    mod.guard.api=multi_api
    assert mod.delete_category(multi_category,multi_rows)==3
finally:
    mod.guard.api=original_api
assert multi_calls[0][0].endswith("/analyses/33")
assert multi_calls[1][0].endswith("/analyses/32?confirm_delete=true")
assert multi_calls[2][0].endswith("/analyses/31?confirm_delete=true")
assert multi_calls[3][0].endswith("/analyses/32")
assert multi_calls[4][0].endswith("/analyses/31")

# A stale category with a single analysis answers 400 on the unconfirmed
# DELETE and must be retried once with the explicit confirm_delete=true guard.
single_category="/language:javascript-typescript/one-shot/shard:single"
single_rows=[analysis(single_category,key=stale_key,analysis_id=41,deletable=True)]
single_calls=[]
def single_api(path,method="GET",body=None):
    single_calls.append((path,method))
    assert method=="DELETE"
    if path.endswith("/analyses/41"):
        raise HTTPError(
            "https://api.github.com/"+path,400,"Bad Request",{},
            io.BytesIO(b'{"message":"Analysis is last of its type and deletion may result in the loss of historical alert data. Please specify confirm_delete."}'),
        )
    if path.endswith("/analyses/41?confirm_delete=true"):
        return {"next_analysis_url":None,"confirm_delete_url":None}
    raise AssertionError(path)
original_api=mod.guard.api
try:
    mod.guard.api=single_api
    assert mod.delete_category(single_category,single_rows)==1
finally:
    mod.guard.api=original_api
assert single_calls[0][0].endswith("/analyses/41")
assert "confirm_delete" not in single_calls[0][0]
assert single_calls[1][0].endswith("/analyses/41?confirm_delete=true")

# Any other 400 must stay fail-closed.
def unrelated_400_api(path,method="GET",body=None):
    raise HTTPError(
        "https://api.github.com/"+path,400,"Bad Request",{},
        io.BytesIO(b'{"message":"Analysis specified is not deletable."}'),
    )
try:
    mod.guard.api=unrelated_400_api
    try:
        mod.delete_category(single_category,single_rows)
        raise AssertionError("unrelated 400 must not be swallowed")
    except HTTPError as exc:
        assert exc.code==400
finally:
    mod.guard.api=original_api

print("CodeQL one-shot cleanup contract passed")
