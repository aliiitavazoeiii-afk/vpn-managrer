import re
HOSTS=tuple(n+'.biya2film.top' for n in ('yek','do','se','chahar','panj','shish'))

def allocate(ids,prior):
    ids=sorted(set(ids))
    result=dict(prior)
    counts=dict.fromkeys(HOSTS,0)
    for sid in ids:
        if sid in result:
            counts[result[sid]]+=1
    for sid in ids:
        if sid not in result:
            host=min(counts,key=counts.get)
            result[sid]=host
            counts[host]+=1
    return result,counts

def snapshot(m):
    with m.db_conn() as db, db.cursor() as c:
        c.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        c.execute("SELECT DISTINCT phone FROM subscriptions WHERE phone ~ %s ORDER BY phone",("^09[0-9]{9}$",))
        phones=[r['phone'] for r in c.fetchall()]
        ids=set()
        for phone in phones:
            for a in m.active_subscriptions(db,phone):
                if a.get('phone')!=phone:raise RuntimeError('subscription phone mismatch')
                if a.get('followup_state')!='cut':ids.add(int(a['id']))
        c.execute("SELECT DISTINCT subscription_id FROM waiting_vpn_controls WHERE state IS DISTINCT FROM 'restored'")
        denied={int(r['subscription_id']) for r in c.fetchall() if r['subscription_id'] is not None}
        print("PORTAL_ACCOUNTS",len(ids),"CONTROL_EXCLUSIONS",len(ids & denied),file=sys.stderr)
        return ids-denied

if __name__=='__main__':
    import server as m,sys,json
    ids=snapshot(m)
    prior=getattr(m,'_NV_SIX',{})
    assigned,counts=allocate(ids,prior)
    print('ELIGIBLE',len(ids),file=sys.stderr)
    for k,v in counts.items(): print(k,v,file=sys.stderr)
    if len(ids)!=int(sys.argv[1]):sys.exit('STOP_COUNT_MISMATCH')
    print("NPV_DATA="+json.dumps([assigned,sorted(ids)]))
