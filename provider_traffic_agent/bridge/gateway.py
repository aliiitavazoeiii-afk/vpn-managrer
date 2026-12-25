# HESAB_PROVIDER_GATEWAY_2
def _pp_gateway_rows(now):
    rows = {}
    try:
        path = _MA12_ROOT / 'provider-v2' / 'balances.json'
        if not path.is_symlink() and path.is_file() and path.stat().st_size < 12000:
            rows = _ma12_json.loads(path.read_text())['servers']
    except Exception:
        pass
    result = {}
    for sid in _MA12_NAMES:
        result[sid] = dict(state='unavailable',remaining_gb=None)
        try:
            row = rows[sid]
            n = _ma12_nonnegative(row['remaining_gb'])
            ts = row['last_observation']['fetched_at']
            if row['state']=='observed' and type(ts) is int and 0<=now-ts<=(300 if n<30 else 900 if n<=100 else 1800)+180:
                result[sid] = dict(state='observed',remaining_gb=n,fetched_at=ts)
        except Exception:
            continue
    return result

@app.get('/v6/maya/provider')
def _pp_gateway(x_sms_gateway_token: str = _ma12_Header(default="")):
    require_token(x_sms_gateway_token)
    now=int(_ma12_time.time())
    return _ma12_JSON(dict(ok=True,source='provider_v2',threshold_gb=10,generated_at=now,
                           servers=_pp_gateway_rows(now)),headers={'Cache-Control':'private,no-store'})
