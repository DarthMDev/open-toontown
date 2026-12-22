import http.server, os, re, json, hashlib, hmac, threading, time, ipaddress, gzip, shutil, collections, urllib.parse, urllib.request
D="/ot/data/phone_logs"; U="/ot/data/users.json"
LOCK=threading.Lock()
FAILS={}   # key -> [timestamps] of failed recovery attempts
def load():
    try: return json.load(open(U))
    except Exception: return {"open_registration":True,"users":{}}
def save(db):
    json.dump(db,open(U+".tmp","w"),indent=1); os.replace(U+".tmp",U); os.chmod(U,0o666)
def pbk(text,salt): return hashlib.pbkdf2_hmac("sha256",text.encode(),bytes.fromhex(salt),100000).hex()
def norm(s): return " ".join(s.lower().split())
def check_name_pw(name,pw):
    if not (2<=len(name)<=20) or not name.replace("_","").replace("-","").isalnum(): return "Usernames are 2-20 letters, numbers, - or _."
    if len(pw)<4: return "Passwords need at least 4 characters."
    return None
def auth(text):
    """returns (error or None, user record or None)"""
    if ":" not in text: return "Please enter a username and password.",None
    name,pw=text.split(":",1); name=name.strip().lower()
    e=check_name_pw(name,pw)
    if e: return e,None
    with LOCK:
        db=load(); u=db["users"].get(name)
        if u is None:
            if not db.get("open_registration",True): return "Unknown user. Ask a parent to add you.",None
            salt=os.urandom(16).hex(); u=db["users"][name]={"salt":salt,"hash":pbk(pw,salt),"dbkey":"user:"+name}
            save(db); return None,u
        # (the name exists: a new player picking a taken name gets here too, so say both)
        if not hmac.compare_digest(u["hash"],pbk(pw,u["salt"])): return "That name is taken, or the password is wrong. New here? Try another name.",None
        if u.get("banned"): return ban_notice(u["banned"]),None
        return None,u
def throttled(keys):
    now=time.time()
    for k in keys:
        FAILS[k]=[t for t in FAILS.get(k,[]) if now-t<3600]
        if len(FAILS[k])>=5: return True
    return False
def note_fail(keys):
    now=time.time()
    for k in keys: FAILS.setdefault(k,[]).append(now)
def set_recovery(text):
    parts=text.split("\n")
    if len(parts)<3: return "Fill in both boxes."
    if ":" not in parts[0] and "|" in parts[0]:                   # signed in with a session token (the page no longer keeps the password)
        name=play_user(parts[0])
        if not name: return "Please sign in again."
    else:
        err,u=auth(parts[0])
        if err or u is None: return err or "Sign in first."
        name=parts[0].split(":",1)[0].strip().lower()
    nick,toon=norm(parts[1]),norm(parts[2])
    if len(nick)<2 or len(toon)<2: return "Answers need at least 2 letters."
    with LOCK:
        db=load(); salt=os.urandom(16).hex()
        db["users"][name]["rec"]={"salt":salt,"nick":pbk(nick,salt),"toon":pbk(toon,salt)}
        save(db)
    return None
GENERIC="Those answers don't match. Ask a parent if you need help."
def recover(text,ip):
    parts=text.split("\n")
    if len(parts)<4: return "Fill in every box."
    name=parts[0].strip().lower(); nick,toon,newpw=norm(parts[1]),norm(parts[2]),parts[3]
    keys=("u:"+name,"ip:"+ip)
    if throttled(keys): return "Too many tries. Try again in an hour or ask a parent."
    e=check_name_pw(name,newpw)
    if e and e.startswith("Passwords"): return e
    with LOCK:
        db=load(); u=db["users"].get(name); rec=(u or {}).get("rec")
        ok=False
        if rec:
            a=hmac.compare_digest(rec["nick"],pbk(nick,rec["salt"]))
            b=hmac.compare_digest(rec["toon"],pbk(toon,rec["salt"]))
            ok=a and b
        else:
            pbk(nick,os.urandom(16).hex())  # keep timing similar
        if not ok:
            note_fail(keys); return GENERIC
        salt=os.urandom(16).hex(); u["salt"]=salt; u["hash"]=pbk(newpw,salt); u["tokver"]=int(u.get("tokver",0))+1   # ends every older session
        save(db)
    FAILS.pop("u:"+name,None)
    return None
CLOG="/ot/data/logs/client.log"; CLOG_MAX=30*1024*1024; CLOG_RATE={}
CLOG_ARCHIVE="/ot/data/logs/client-archive"; CLOG_KEEP=30
def archive_client_log():
    """The log is full: move it aside and start a fresh one at once (so no line is lost), then gzip the old one in the background.
    Only the newest CLOG_KEEP archives are kept. Call with LOCK held."""
    os.makedirs(CLOG_ARCHIVE,exist_ok=True)
    stamp=time.strftime("%Y%m%d-%H%M%S",time.gmtime()); n=0
    moved=os.path.join(CLOG_ARCHIVE,"client-%s.log"%stamp)
    while os.path.exists(moved) or os.path.exists(moved+".gz"):
        n+=1; moved=os.path.join(CLOG_ARCHIVE,"client-%s-%d.log"%(stamp,n))
    os.replace(CLOG,moved)
    def pack():
        try:
            with open(moved,"rb") as a, gzip.open(moved+".gz","wb") as b: shutil.copyfileobj(a,b)
            os.remove(moved)
            old=sorted((f for f in os.listdir(CLOG_ARCHIVE) if f.endswith(".gz")),key=lambda f:os.path.getmtime(os.path.join(CLOG_ARCHIVE,f)))
            for f in old[:-CLOG_KEEP]: os.remove(os.path.join(CLOG_ARCHIVE,f))
        except Exception: pass
    threading.Thread(target=pack,daemon=True).start()
def client_log(ip,text):
    now=time.time(); q=CLOG_RATE.setdefault(ip,[]); q[:]=[t for t in q if now-t<3600]
    if len(q)>=6000: return False
    try:
        q.append(now)
        with LOCK:
            if os.path.exists(CLOG) and os.path.getsize(CLOG)>CLOG_MAX:
                try: archive_client_log()
                except Exception: pass   # never let a failed archive stop the log
            line=text[:1500].replace(chr(10)," | ")
            with open(CLOG,"a",encoding="utf8") as f: f.write("%s %s %s%s"%(time.strftime("%Y-%m-%d %H:%M:%S",time.gmtime(now)),ip,line,chr(10)))
    except Exception: return False
    return True
# ---- the moderator panel (/mod/): for accounts marked "admin" in users.json. The districts write who is playing to
# MOD/online-<district>.json and carry out the commands left in MOD/cmd/ (toontown/ai/ModToolsAI.py).
MOD="/ot/data/mod"; MOD_PAGE="/ot/mod.html"; MOD_LOG=os.path.join(MOD,"audit.log"); SESSION_HOURS=24*30
# "Share device log" in the web app: the player's log goes to a Discord channel as a text file. The webhook address is a
# secret kept on the server (one line in this file), so the page never sees it. No file, no sending.
SHARE_HOOK_FILE="/ot/data/log_share_webhook"; SHARE_MAX=1024*1024; SHARE_SENT=collections.deque(); SHARE_LOCK=threading.Lock()
def share_log_allowed(ip):
    now=time.time()
    with SHARE_LOCK:
        while SHARE_SENT and now-SHARE_SENT[0][0]>3600: SHARE_SENT.popleft()
        if len(SHARE_SENT)>=30 or sum(1 for t,i in SHARE_SENT if i==ip and now-t<600)>=3: return False
        SHARE_SENT.append((now,ip))
    return True
def share_label(text,n): return " ".join(urllib.parse.unquote(text or "").split())[:n]
def share_slug(text,n): return re.sub(r"[^A-Za-z0-9]+","-",text).strip("-")[:n]
def share_log(ip,raw,name="",note=""):
    try: url=open(SHARE_HOOK_FILE).read().strip()
    except OSError: url=""
    if not url: return 503,"Sending logs is not set up on this server."
    if not raw or len(raw)>SHARE_MAX: return 413,"That log is too big to send."
    if not share_log_allowed(ip): return 429,"Too many logs sent. Try again later."
    text=raw.decode("utf-8","replace")
    who=share_label(name,40); note=share_label(note,200)
    if not who: who=(re.findall(r"session user: ([A-Za-z0-9 _.'-]{1,32}?) route ",text) or ["unknown"])[-1]
    msg="Device log from **%s**"%re.sub(r"[*`_~|<>\\]","",who)+(": "+note if note else "")
    fname="_".join(x for x in ("tta-log",share_slug(who,32),share_slug(note,40),time.strftime("%Y%m%d-%H%M%S")) if x)+".txt"
    b="----tta"+os.urandom(12).hex()
    data=("--%s\r\nContent-Disposition: form-data; name=\"payload_json\"\r\nContent-Type: application/json\r\n\r\n%s\r\n"%(b,json.dumps({"content":msg,"allowed_mentions":{"parse":[]}}))+
          "--%s\r\nContent-Disposition: form-data; name=\"files[0]\"; filename=\"%s\"\r\nContent-Type: text/plain; charset=utf-8\r\n\r\n"%(b,fname)).encode()+text.encode()+("\r\n--%s--\r\n"%b).encode()
    try: urllib.request.urlopen(urllib.request.Request(url,data,{"Content-Type":"multipart/form-data; boundary="+b,"User-Agent":"TTA-log-share"}),timeout=20).close()
    except Exception as e:
        print("share log: post failed:",type(e).__name__,getattr(e,"code",""),flush=True); return 502,"The log could not be sent."
    return 200,"ok"
def mod_secret():
    p=os.path.join(MOD,"secret")
    try: return bytes.fromhex(open(p).read().strip())
    except Exception:
        os.makedirs(MOD,exist_ok=True); s=os.urandom(32); open(p,"w").write(s.hex()); os.chmod(p,0o600); return s
def mod_token(name):
    exp=str(int(time.time())+SESSION_HOURS*3600); msg=name+"|"+exp
    return msg+"|"+hmac.new(mod_secret(),msg.encode(),hashlib.sha256).hexdigest()
def mod_user(token):
    """the moderator's account name for a valid, unexpired session token from an account that is still an admin, else None"""
    try:
        name,exp,sig=token.split("|")
        if not hmac.compare_digest(sig,hmac.new(mod_secret(),(name+"|"+exp).encode(),hashlib.sha256).hexdigest()): return None
        if int(exp)<time.time(): return None
        u=load()["users"].get(name)
        return name if u and u.get("admin") and not u.get("banned") else None
    except Exception: return None
# ---- game session tokens. /auth hands the page a signed token ("name|expires|version|signature") and the page keeps that instead of the
# password; the game then sends the token (not the bare name) when it connects, and the UberDOG checks it with the same secret
# (otp/login/AstronLoginManagerUD.py has the matching check; keep the two in step). A password change (reset or recovery) bumps the
# account's "tokver", which ends every older session. The tag "play|" keeps these from ever passing as a moderator-panel token.
PLAY_DAYS=30
def play_token(name,u):
    msg="%s|%d|%d"%(name,int(time.time())+PLAY_DAYS*86400,int(u.get("tokver",0)))
    return msg+"|"+hmac.new(mod_secret(),("play|"+msg).encode(),hashlib.sha256).hexdigest()
def ban_span(seconds):
    """a length of time in words, to the minute, naming its two largest parts"""
    minutes=max(1,int(round(seconds/60)))
    parts=[(minutes//1440,"day"),(minutes%1440//60,"hour"),(minutes%60,"minute")]
    return " and ".join("%d %s%s"%(n,unit,"" if n==1 else "s") for n,unit in [p for p in parts if p[0]][:2])
def ban_notice(ban,what="This account"):
    """what a banned player is told: how long the ban is, how much of it is left, and what it was for"""
    if not isinstance(ban,dict): return what+" is banned."
    until=ban.get("until"); now=time.time()
    if until:
        length=until-ban.get("time",now); left=until-now
        msg="%s is banned for %s"%(what,ban_span(length))
        if length-left>=60: msg+=" (%s left)"%ban_span(left)
    else: msg=what+" is permanently banned"
    reason=str(ban.get("reason") or "").strip()
    return msg+"."+(" Reason: "+reason if reason else "")
def ip_ban_notice(ip):
    return ban_notice(ipbans().get(ip_key(ip)),"This connection")
def token_ban(token):
    """the ban notice for a genuine, unexpired token of an account that is now banned, else None"""
    try:
        name,exp,ver,sig=str(token).strip().split("|")
        if not hmac.compare_digest(sig,hmac.new(mod_secret(),("play|%s|%s|%s"%(name,exp,ver)).encode(),hashlib.sha256).hexdigest()): return None
        if int(exp)<time.time(): return None
        banned=(load()["users"].get(name) or {}).get("banned")
        return ban_notice(banned) if banned else None
    except Exception: return None
def play_user(token):
    """the account name for a valid, unexpired token whose account still exists, isn't banned and hasn't changed its password since, else None"""
    try:
        name,exp,ver,sig=str(token).strip().split("|")
        if not hmac.compare_digest(sig,hmac.new(mod_secret(),("play|%s|%s|%s"%(name,exp,ver)).encode(),hashlib.sha256).hexdigest()): return None
        if int(exp)<time.time(): return None
        u=load()["users"].get(name)
        if not u or u.get("banned") or int(ver)!=int(u.get("tokver",0)): return None
        return name
    except Exception: return None
def mod_audit(by,what):
    os.makedirs(MOD,exist_ok=True)
    with LOCK, open(MOD_LOG,"a",encoding="utf8") as f: f.write("%s %s %s\n"%(time.strftime("%Y-%m-%d %H:%M:%S",time.gmtime()),by,what.replace("\n"," ")))
# ---- IP bans. A banned address cannot sign in or open a game connection (wsbridge.py reads the same file). Addresses are kept as written
# for IPv4 and as the /64 network for IPv6 (one home gets a whole /64, so banning one address of it would change nothing). The addresses
# each account signed in from are remembered on the account ("ips") so a moderator can ban them from the Accounts tab.
IPBANS=os.path.join(MOD,"ipbans.json")
def ip_key(ip):
    try: a=ipaddress.ip_address(str(ip or "").split(",")[0].strip())
    except ValueError: return None
    if a.version==6:
        if a.ipv4_mapped: return str(a.ipv4_mapped)
        return str(ipaddress.ip_network(str(a)+"/64",strict=False))
    return str(a)
def ipbans():
    try:
        v=json.load(open(IPBANS)); return v if isinstance(v,dict) else {}
    except Exception: return {}
def ip_banned(ip):
    k=ip_key(ip); return bool(k) and k in ipbans()
def ipbans_write(bans):
    os.makedirs(MOD,exist_ok=True); json.dump(bans,open(IPBANS+".tmp","w")); os.replace(IPBANS+".tmp",IPBANS)
def note_ip(name,ip):
    k=ip_key(ip)
    if not k: return
    with LOCK:
        db=load(); u=db["users"].get(name)
        if not u: return
        ips=u.setdefault("ips",{}); now=int(time.time())
        if now-ips.get(k,0)<86400: return
        ips[k]=now
        for old in sorted(ips,key=ips.get)[:-6]: del ips[old]
        save(db)
# the game's database (Astron's YAML files): accounts, their toons, and which account each toon belongs to
GAMEDB="/ot/src/astron/databases"; GAMEDB_CACHE={"t":0,"v":None}
def yaml_value(v):
    v=v.strip()
    if v.startswith("(") and v.endswith(")"): v=v[1:-1]
    if v.startswith('"') and v.endswith('"'): v=v[1:-1].replace('\\"','"')
    if v.startswith('"') and v.endswith('"'): v=v[1:-1]
    return v
def yaml_fields(path):
    out={}
    try:
        for line in open(path,encoding="utf8",errors="replace"):
            if line.startswith("class:"): out["class"]=line.split(":",1)[1].strip()
            elif line.startswith("  ") and ":" in line:
                k,v=line.strip().split(":",1)
                if k in ("ACCOUNT_AV_SET","ACCOUNT_ID","CREATED","LAST_LOGIN","ACCESS_LEVEL","setName","setMaxHp","setHp","setMoney","setBankMoney","setLastHood"): out[k]=yaml_value(v)
    except OSError: pass
    return out
def game_db():
    """{"accounts": {name: {created, lastLogin, toons:[{avId,name,maxHp,beans}]}}, "owner": {avId: name}}, read at most every 30 s"""
    if GAMEDB_CACHE["v"] is not None and time.time()-GAMEDB_CACHE["t"]<30: return GAMEDB_CACHE["v"]
    accounts={}; owner={}; names={}
    try: ids=json.load(open(os.path.join(GAMEDB,"accounts.json")))
    except Exception: ids={}
    for name,accId in ids.items():
        a=yaml_fields(os.path.join(GAMEDB,"astrondb","%s.yaml"%accId))
        toons=[]
        for avId in re.findall(r"\d+",a.get("ACCOUNT_AV_SET","")):
            if avId=="0": continue
            t=yaml_fields(os.path.join(GAMEDB,"astrondb","%s.yaml"%avId))
            if not t: continue
            owner[int(avId)]=name; names[int(avId)]=t.get("setName","")
            num=lambda k: int(t[k]) if t.get(k,"").lstrip("-").isdigit() else 0
            toons.append({"avId":int(avId),"name":t.get("setName",""),"maxHp":num("setMaxHp"),"beans":num("setMoney")+num("setBankMoney")})
        accounts[name]={"created":a.get("CREATED",""),"lastLogin":a.get("LAST_LOGIN",""),"toons":toons}
    GAMEDB_CACHE.update(t=time.time(),v={"accounts":accounts,"owner":owner,"names":names})
    return GAMEDB_CACHE["v"]
def mod_accounts():
    db=game_db(); online={t["avId"]:d["district"] for d in mod_state(False)["districts"] for t in d.get("toons",[])}
    out=[]; bans=ipbans()
    for name,u in load()["users"].items():
        g=db["accounts"].get(name,{})
        toons=[dict(t,online=online.get(t["avId"],"")) for t in g.get("toons",[])]
        out.append({"name":name,"admin":bool(u.get("admin")),"banned":u.get("banned") or None,"recovery":bool(u.get("rec")),
                    "notes":u.get("notes",[]),"ips":sorted(u.get("ips",{}),key=lambda k:-u["ips"][k]),"ipBanned":any(k in bans for k in u.get("ips",{})),
                    "created":g.get("created",""),"lastLogin":g.get("lastLogin",""),"toons":toons,"online":any(t["online"] for t in toons)})
    return {"accounts":out}
# ---- chat logs (the panel's Chat tab). The districts' chat filter (toontown/chat/ChatFilter.py) writes every typed message to CHATLOG, one JSON
# line each: time, avId, kind (open or whisper), to (who a whisper went to, else 0), status (ok, caught, muted or flood), said, shown. When it passes
# its size limit it is gzipped into chat-archive/ beside it and started again; a search can reach the newest archives too. Whispers are private,
# so a search that names a toon, a word or the whispers goes in the activity log (once per ten minutes for the same search, so the page following
# new messages doesn't fill it).
CHATLOG=os.environ.get("CHAT_LOG","/ot/data/logs/chat.log"); CHAT_ARCHIVE=os.path.join(os.path.dirname(CHATLOG),"chat-archive"); CHAT_AUDITED={}
def chat_lines(path):
    try:
        with (gzip.open(path,"rt",encoding="utf8",errors="replace") if path.endswith(".gz") else open(path,encoding="utf8",errors="replace")) as f:
            yield from f
    except (OSError,EOFError): return
def mod_chat(q,by):
    """(error, {"rows":[...oldest first...], "older": time to pass as "before" for the next page or 0, "note": text}) for the Chat tab. q: parsed query."""
    g=lambda k:(q.get(k) or [""])[0].strip()
    def num(k):
        try: return max(0,int(g(k)))
        except ValueError: return 0
    db=game_db(); names=db["names"]; owner=db["owner"]
    limit=min(300,num("limit") or 100); before,since,until,avId=num("before"),num("since"),num("until"),num("avId")
    kind=g("kind") if g("kind") in ("open","whisper") else ""
    status=g("status"); statuses=("caught","muted","flood") if status=="problem" else (status,) if status in ("ok","caught","muted","flood") else ()
    text=g("q").lower()[:60]; who=g("who").lower()[:30]; ids={avId} if avId else set()
    if who:
        if len(who)<2: return "Type at least two letters of the toon or account.",None
        ids|={a for a,n in names.items() if who in n.lower()}|{a for a,acct in owner.items() if who in acct.lower()}
        if not ids: return None,{"rows":[],"older":0,"note":"No toon or account matches that."}
    ids=set(sorted(ids)[:300])
    quick=[t for t in [text] if t and t.isascii() and '"' not in t and chr(92) not in t]        # the file stores non-ASCII text escaped, so only plain words can be checked on the raw line
    def keep(r):
        t=r.get("time",0)
        if (before and t>=before) or (since and t<since) or (until and t>until): return False
        if kind and r.get("kind")!=kind: return False
        if statuses and r.get("status") not in statuses: return False
        if ids and r.get("avId") not in ids and r.get("to") not in ids: return False
        return not text or text in ((r.get("said") or "")+" "+(r.get("shown") or "")).lower()
    files=[CHATLOG]
    if g("archive")=="1":
        try: files+=sorted((os.path.join(CHAT_ARCHIVE,f) for f in os.listdir(CHAT_ARCHIVE) if f.endswith(".log.gz")),reverse=True)[:6]
        except OSError: pass
    found=[]                                                    # newest file first; stop once a newer file already gave a whole page
    for path in files:
        chunk=collections.deque(maxlen=limit+1)
        for line in chat_lines(path):
            if quick and quick[0] not in line.lower(): continue
            try: r=json.loads(line)
            except ValueError: continue
            if isinstance(r,dict) and keep(r): chunk.append(r)
        found=list(chunk)+found; found=found[-(limit+1):]
        if len(found)>limit: break
    older=0
    if len(found)>limit:                                        # one more than a page: there is something older. Cut the page where the second changes, so the next page loses nothing
        rows=found[1:]
        if found[0].get("time")==rows[0].get("time") and any(r.get("time")!=rows[0].get("time") for r in rows): rows=[r for r in rows if r.get("time")!=rows[0].get("time")]
        older=rows[0].get("time",0)
    else: rows=found
    out=[]
    for r in rows:
        a=r.get("avId"); to=r.get("to") or 0
        out.append({"t":r.get("time",0),"avId":a,"name":names.get(a,""),"account":owner.get(a,""),"kind":r.get("kind",""),"to":to,"toName":names.get(to,"") if to else "",
                    "status":r.get("status",""),"said":r.get("said",""),"shown":r.get("shown","")})
    if not before and not since and (ids or text or kind=="whisper"):
        now=time.time(); key=(by,tuple(sorted(ids)),text,kind,status)
        for k in [k for k,t in CHAT_AUDITED.items() if now-t>600]: del CHAT_AUDITED[k]
        if key not in CHAT_AUDITED:
            CHAT_AUDITED[key]=now
            mod_audit(by,"searched the chat log (%s)"%", ".join(x for x in [("toon %s"%", ".join(names.get(a,str(a)) for a in sorted(ids)[:3])+(" and more" if len(ids)>3 else "")) if ids else "",
                                                                              ("words %r"%text) if text else "", "whispers" if kind=="whisper" else "", ("only %s"%status) if status else ""] if x))
    return None,{"rows":out,"older":older,"note":""}
REPORTS=os.path.join(MOD,"reports.jsonl"); REPORT_STATE=os.path.join(MOD,"reports-state.json")
def mod_reports():
    owner=game_db()["owner"]
    try: st=json.load(open(REPORT_STATE))
    except Exception: st={}
    online={t["avId"]:(d["district"],t["where"]) for d in mod_state(False)["districts"] for t in d.get("toons",[])}
    out=[]
    try: lines=open(REPORTS,encoding="utf8").read().splitlines()[-500:]
    except OSError: lines=[]
    for line in lines:
        try: r=json.loads(line)
        except ValueError: continue
        r["reporterAccount"]=owner.get(r.get("reporter"),""); r["targetAccount"]=owner.get(r.get("target"),"")
        r["targetOnline"]=online.get(r.get("target"))
        r.update(st.get(r["id"],{}))
        out.append(r)
    out.reverse()
    return {"reports":out,"open":sum(1 for r in out if r.get("status")!="resolved")}
def mod_state(withLog=True):
    accounts=game_db()["owner"]
    districts=[]
    for f in sorted(os.listdir(MOD)) if os.path.isdir(MOD) else []:
        if not (f.startswith("online-") and f.endswith(".json")): continue
        try: d=json.load(open(os.path.join(MOD,f)))
        except Exception: continue
        d["stale"]=time.time()-d.get("updated",0)>30
        for t in d.get("toons",[]): t["account"]=accounts.get(t["avId"],"")
        districts.append(d)
    if not withLog: return {"districts":districts}
    users=load()["users"]
    banned=[dict(name=k,**v["banned"]) if isinstance(v.get("banned"),dict) else {"name":k} for k,v in users.items() if v.get("banned")]
    try: log=open(MOD_LOG,encoding="utf8").read().splitlines()[-40:][::-1]
    except Exception: log=[]
    try: openReports=mod_reports()["open"]
    except Exception: openReports=0
    return {"now":int(time.time()),"districts":districts,"banned":banned,"log":log,"accountCount":len(users),"openReports":openReports,
            "ipBans":sorted(({"ip":k,**v} for k,v in ipbans().items()),key=lambda b:-b.get("time",0))}
def mod_command(action,avId,text,by,**extra):
    os.makedirs(os.path.join(MOD,"cmd"),exist_ok=True); os.makedirs(os.path.join(MOD,"done"),exist_ok=True)
    now=time.time()
    for sub in ("cmd","done"):                           # tidy up: the districts ignore commands older than a minute
        for f in os.listdir(os.path.join(MOD,sub)):
            p=os.path.join(MOD,sub,f)
            try:
                if now-os.path.getmtime(p)>180: os.remove(p)
            except OSError: pass
    cid="%d-%s.json"%(int(now*1000),os.urandom(3).hex()); p=os.path.join(MOD,"cmd",cid)
    json.dump(dict(extra,action=action,avId=int(avId),text=text,by=by,time=now),open(p+".tmp","w")); os.replace(p+".tmp",p)
    return cid
def ban_until(req):
    """the time a ban ends when the moderator chose a length in hours (0 or missing: until someone lifts it), else None"""
    try: hours=float(req.get("hours") or 0)
    except (TypeError, ValueError): return None
    return int(time.time()+min(hours,24*365)*3600) if hours>0 else None
def sweep_bans():
    """lift bans whose time is up (the game's sign-in check only looks at whether an account is marked banned)"""
    while True:
        time.sleep(60)
        try:
            now=time.time()
            with LOCK:
                db=load(); changed=False
                for u in db["users"].values():
                    b=u.get("banned")
                    if isinstance(b,dict) and b.get("until") and b["until"]<=now: u.pop("banned",None); changed=True
                if changed: save(db)
                bans=ipbans(); gone=[k for k,v in bans.items() if v.get("until") and v["until"]<=now]
                for k in gone: del bans[k]
                if gone: ipbans_write(bans)
        except Exception: pass
def mod_action(req,by):
    """returns (error or None, result dict)"""
    action=req.get("action"); text=str(req.get("text",""))[:250].strip()
    if action in ("message","kick"):
        avId=int(req.get("avId",0))
        if not avId: return "Pick a toon.",None
        if action=="message" and not text: return "Write a message.",None
        cid=mod_command(action,avId,text,by); mod_audit(by,"%s toon %s (%s) %s"%(action,avId,req.get("name",""),text)); return None,{"id":cid}
    if action=="broadcast":
        if not text: return "Write a message.",None
        cid=mod_command("message",0,text,by); mod_audit(by,"broadcast "+text); return None,{"id":cid}
    if action in ("ban","unban"):
        name=str(req.get("account","")).strip().lower()
        with LOCK:
            db=load(); u=db["users"].get(name)
            if u is None: return "No account called %s."%name,None
            if action=="ban":
                if u.get("admin"): return "Admin accounts can't be banned here.",None
                u["banned"]={"reason":text,"by":by,"time":int(time.time())}
                until=ban_until(req)
                if until: u["banned"]["until"]=until
            else: u.pop("banned",None)
            banned=u.get("banned")
            save(db)
        mod_audit(by,"%s account %s %s"%(action,name,text))
        ids=[]
        if action=="ban":                                # log out every toon of that account that is playing now
            for d in mod_state()["districts"]:
                for t in d.get("toons",[]):
                    if t.get("account")==name: ids.append(mod_command("ban",t["avId"],ban_notice(banned),by))
        return None,{"ids":ids}
    if action=="ipban":
        name=str(req.get("account","")).strip().lower(); now=int(time.time())
        with LOCK:
            db=load(); u=None
            if name:
                u=db["users"].get(name)
                if u is None: return "No account called %s."%name,None
                if u.get("admin"): return "Admin accounts can't be banned here.",None
                keys=list(u.get("ips",{}))
                if not keys: return "No IP address is on record for that account yet (it has not signed in since this was added).",None
            else:
                k=ip_key(req.get("ip"))
                if not k: return "That is not an IP address.",None
                keys=[k]
            adminIps={k for v in db["users"].values() if v.get("admin") for k in v.get("ips",{})}
            keys=[k for k in keys if k not in adminIps]
            if not keys: return "That address is shared with an admin account, so it can't be banned.",None
            bans=ipbans()
            until=ban_until(req)
            for k in keys:
                bans[k]={"reason":text,"by":by,"time":now,"account":name}
                if until: bans[k]["until"]=until
            ipbans_write(bans)
            if u is not None and not u.get("banned"):
                u["banned"]={"reason":text,"by":by,"time":now}
                if until: u["banned"]["until"]=until
                save(db)
        mod_audit(by,"ipban %s %s %s"%(name or "-",",".join(keys),text))
        ids=[]
        if name:                                         # log out every toon of that account that is playing now
            for d in mod_state()["districts"]:
                for t in d.get("toons",[]):
                    if t.get("account")==name: ids.append(mod_command("ban",t["avId"],ban_notice(bans[keys[0]]),by))
        return None,{"ips":keys,"ids":ids}
    if action=="ipunban":
        k=ip_key(req.get("ip"))
        if not k: return "That is not an IP address.",None
        with LOCK:
            bans=ipbans()
            if k not in bans: return "That address is not banned.",None
            del bans[k]; ipbans_write(bans)
        mod_audit(by,"ipunban "+k); return None,{}
    if action=="resetpw":
        name=str(req.get("account","")).strip().lower()
        with LOCK:
            db=load(); u=db["users"].get(name)
            if u is None: return "No account called %s."%name,None
            if u.get("admin"): return "An admin account's password can't be reset here.",None
            alphabet="abcdefghjkmnpqrstuvwxyz23456789"; pw="".join(alphabet[b%len(alphabet)] for b in os.urandom(8))
            salt=os.urandom(16).hex(); u["salt"]=salt; u["hash"]=pbk(pw,salt); u["tokver"]=int(u.get("tokver",0))+1; save(db)
        mod_audit(by,"password reset for "+name)      # (the new password is never written to the log)
        return None,{"password":pw}
    if action=="note":
        name=str(req.get("account","")).strip().lower()
        if not text: return "Write a note.",None
        with LOCK:
            db=load(); u=db["users"].get(name)
            if u is None: return "No account called %s."%name,None
            notes=u.setdefault("notes",[]); notes.append({"by":by,"time":int(time.time()),"text":text}); del notes[:-20]; save(db)
        mod_audit(by,"note on %s: %s"%(name,text)); return None,{}
    if action=="edit": return mod_edit(req,by)
    if action in ("resolve","reopen"):
        rid=str(req.get("id",""))
        with LOCK:
            try: st=json.load(open(REPORT_STATE))
            except Exception: st={}
            if action=="resolve": st[rid]={"status":"resolved","resolvedBy":by,"resolvedAt":int(time.time()),"note":text}
            else: st.pop(rid,None)
            json.dump(st,open(REPORT_STATE+".tmp","w")); os.replace(REPORT_STATE+".tmp",REPORT_STATE)
        mod_audit(by,"%s report %s %s"%(action,rid,text)); return None,{}
    return "Unknown action.",None
def mod_result(cid):
    try: return json.load(open(os.path.join(MOD,"done",os.path.basename(cid))))
    except Exception: return {"ok":False,"pending":True}
def mod_wait(cid,seconds=8):
    end=time.time()+seconds
    while time.time()<end:
        r=mod_result(cid)
        if not r.get("pending"): return r
        time.sleep(0.25)
    return {"ok":False,"result":"No district answered. The game server may be restarting."}
def online_toon(avId):
    for d in mod_state(False)["districts"]:
        if d.get("stale"): continue
        for t in d.get("toons",[]):
            if t["avId"]==avId: return dict(t,district=d["district"])
    return None
EDIT_OPS=("money","bank","maxHp","heal","name","pinkSlips","emotes","teleport","gags","cheesy","maxtoon","gift")
def mod_toon(avId,by):
    """everything the panel shows on a toon's page: read from the database by a district, plus where it is now"""
    cid=mod_command("inspect",avId,"",by,anyDistrict=True); r=mod_wait(cid)
    if not r.get("ok"): return r.get("result") or "Could not read that toon.",None
    toon=r["result"]; db=game_db()
    toon["account"]=db["owner"].get(avId,""); toon["online"]=online_toon(avId)
    toon["friends"]=[{"avId":f,"name":db["names"].get(f,""),"online":bool(online_toon(f))} for f in toon.get("friends",[])]
    return None,toon
def mod_edit(req,by):
    avId=int(req.get("avId",0)); op=req.get("op")
    if not avId or op not in EDIT_OPS: return "Unknown change.",None
    value=req.get("value")
    if isinstance(value,str): value=value[:60]
    elif isinstance(value,list): value=[int(v) for v in value[:2]]
    elif value is not None: value=int(value)
    playing=online_toon(avId)
    cid=mod_command("edit",avId,"",by,anyDistrict=not playing,op=op,value=value,add=bool(req.get("add")))
    r=mod_wait(cid)
    mod_audit(by,"edit toon %s (%s) %s %s%s -> %s"%(avId,req.get("name",""),op,"+" if req.get("add") else "",value,r.get("result")))
    GAMEDB_CACHE["t"]=0                                   # names and beans may have changed
    if not r.get("ok"): return r.get("result") or "That didn't work.",None
    return None,{"result":r["result"],"live":bool(playing)}
def mod_items():
    try: return {"items":json.load(open(os.path.join(MOD,"items.json")))}
    except Exception: return {"items":[]}
# ---- push notifications for players who installed the game (Web Push). A player turns them on in the game's settings; the page
# sends its subscription here, and a moderator writes a message in the panel's Events tab that goes to every subscription.
# Needs the pywebpush package (in the Docker image); without it everything else still works and the panel says so.
PUSH=os.path.join("/ot/data","push"); PUSH_SUBS=os.path.join(PUSH,"subs.json"); PUSH_SENT=os.path.join(PUSH,"sent.json"); PUSH_KEY=os.path.join(PUSH,"vapid_private.pem")
PUSH_SITE="https://toontown.puffsco.com"; PUSH_RATE={}; PUSH_BUSY=[False]
# the kinds of message a player can choose; the game's settings list the same keys
PUSH_TOPICS={"invasions":"Cog invasions","bingo":"Bingo night","beans":"Extra beans","events":"Events","players":"Player count"}
def push_wants(rec,topic): return topic in rec.get("topics",list(PUSH_TOPICS))
# ready-made messages for the panel's Events tab, so a moderator can send one with a tap instead of typing it out. {players} in a
# message becomes the number of toons online when it is sent.
PUSH_PRESETS=os.path.join(PUSH,"presets.json")
PUSH_PRESETS_STARTER=[
    {"id":"invasion","label":"Cog invasion","topic":"invasions","title":"Cog invasion!","text":"A Cog invasion is taking over Toontown. Join the fight!"},
    {"id":"bingo","label":"Bingo night","topic":"bingo","title":"Bingo night","text":"Bingo night starts in 10 minutes in Toon Valley. Grab a card!"},
    {"id":"beans","label":"Extra beans","topic":"beans","title":"Double jellybeans!","text":"Double jellybeans for the next hour. Jump in!"},
    {"id":"event","label":"Event starting","topic":"events","title":"Event starting","text":"A special event is starting in Toontown. Come join in!"},
    {"id":"players","label":"Player count","topic":"players","title":"Toons are online","text":"{players} toons are playing right now. Come say hi!"},
]
def push_presets():
    v=push_read(PUSH_PRESETS,None)
    return v if isinstance(v,list) else [dict(p) for p in PUSH_PRESETS_STARTER]
def push_preset_save(p,by):
    topic=p.get("topic"); label=str(p.get("label") or p.get("title") or "").strip()[:30]
    title=str(p.get("title") or "").strip()[:60]; text=str(p.get("text") or "").strip()[:200]
    if topic not in PUSH_TOPICS or not label or not title or not text: return "A preset needs a kind, a name, a title and a message."
    pid=re.sub(r"[^a-z0-9]+","-",label.lower()).strip("-") or "preset"
    with LOCK:
        lst=[x for x in push_presets() if x.get("id")!=pid]
        if len(lst)>=20: return "That is plenty of presets. Delete one first."
        lst.append({"id":pid,"label":label,"topic":topic,"title":title,"text":text}); push_write(PUSH_PRESETS,lst)
    mod_audit(by,"push preset saved: "+label); return None
def push_preset_delete(pid,by):
    with LOCK: push_write(PUSH_PRESETS,[x for x in push_presets() if x.get("id")!=pid])
    mod_audit(by,"push preset deleted: "+str(pid)[:30])
def push_online_count():
    try: return sum(len(d["toons"]) for d in mod_state(False)["districts"])
    except Exception: return 0
def push_hosts_ok(url):
    """only the browsers' own push services: the server posts to this address, so it must never be an address the player chose"""
    m=re.match(r"^https://([a-z0-9.-]+)(?::443)?/[A-Za-z0-9_./~%=+:-]{8,1500}$",url or "")
    if not m: return False
    h=m.group(1)
    return h in ("web.push.apple.com","fcm.googleapis.com","updates.push.services.mozilla.com") or h.endswith(".notify.windows.com") or h.endswith(".push.apple.com")
def push_read(path,default):
    try: return json.load(open(path,encoding="utf8"))
    except Exception: return default
def push_write(path,obj):
    os.makedirs(PUSH,exist_ok=True); tmp=path+".tmp"
    with open(tmp,"w",encoding="utf8") as f: json.dump(obj,f)
    os.replace(tmp,path)
def push_public_key():
    """the server's public push key (base64url), made once and kept in /ot/data/push; None when pywebpush is missing"""
    try:
        import base64
        from py_vapid import Vapid
        from cryptography.hazmat.primitives import serialization
        os.makedirs(PUSH,exist_ok=True)
        v=Vapid()
        if os.path.exists(PUSH_KEY): v=Vapid.from_file(PUSH_KEY)
        else: v.generate_keys(); v.save_key(PUSH_KEY); os.chmod(PUSH_KEY,0o600)
        raw=v.public_key.public_bytes(serialization.Encoding.X962,serialization.PublicFormat.UncompressedPoint)
        return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()
    except Exception: return None
def push_subscribe(body,ip):
    now=time.time(); PUSH_RATE[ip]=[x for x in PUSH_RATE.get(ip,[]) if now-x<3600]
    if len(PUSH_RATE[ip])>=20: return "Too many tries. Try again later."
    PUSH_RATE[ip].append(now)
    try:
        j=json.loads(body); s=j.get("subscription") or {}; ep=s.get("endpoint"); k=s.get("keys") or {}
        topics=[x for x in (j.get("topics") if isinstance(j.get("topics"),list) else list(PUSH_TOPICS)) if x in PUSH_TOPICS]
        if not push_hosts_ok(ep) or not isinstance(k.get("p256dh"),str) or not isinstance(k.get("auth"),str) or len(k["p256dh"])>200 or len(k["auth"])>60: return "Not a valid subscription."
    except Exception: return "Not a valid subscription."
    with LOCK:
        subs=push_read(PUSH_SUBS,{})
        if len(subs)>=5000 and ep not in subs: return "Full."
        subs[ep]={"sub":{"endpoint":ep,"keys":{"p256dh":k["p256dh"],"auth":k["auth"]}},"t":subs.get(ep,{}).get("t",int(now)),"topics":topics}
        push_write(PUSH_SUBS,subs)
    return None
def push_unsubscribe(body):
    try: ep=json.loads(body).get("endpoint")
    except Exception: return
    with LOCK:
        subs=push_read(PUSH_SUBS,{})
        if subs.pop(ep,None) is not None: push_write(PUSH_SUBS,subs)
def push_state():
    sent=push_read(PUSH_SENT,[])
    subs=push_read(PUSH_SUBS,{})
    return {"ready":push_public_key() is not None,"subscribers":len(subs),"busy":PUSH_BUSY[0],"history":sent[-15:][::-1],"presets":push_presets(),
            "topics":[{"key":k,"name":n,"count":sum(1 for r in subs.values() if push_wants(r,k))} for k,n in PUSH_TOPICS.items()]}
def push_deliver(rec,title,text,url,by,topic):
    ok=gone=failed=0
    try:
        from pywebpush import webpush, WebPushException
        data=json.dumps({"title":title,"body":text,"url":url})
        for ep,r in list(push_read(PUSH_SUBS,{}).items()):
            if not push_wants(r,topic): continue
            try: webpush(subscription_info=r["sub"],data=data,vapid_private_key=PUSH_KEY,vapid_claims={"sub":PUSH_SITE},ttl=86400,timeout=10); ok+=1
            except WebPushException as e:
                code=getattr(getattr(e,"response",None),"status_code",0)
                if code in (404,410): gone+=1; rec.setdefault("dead",[]).append(ep)
                else: failed+=1
            except Exception: failed+=1
    except Exception as e: failed+=1; rec["error"]=str(e)[:120]
    dead=rec.pop("dead",[])
    with LOCK:
        if dead:
            subs=push_read(PUSH_SUBS,{})
            for ep in dead: subs.pop(ep,None)
            push_write(PUSH_SUBS,subs)
        rec.update(ok=ok,gone=gone,failed=failed,done=True)
        hist=push_read(PUSH_SENT,[]); hist=[h for h in hist if h.get("t")!=rec["t"]]+[rec]; push_write(PUSH_SENT,hist[-100:])
    PUSH_BUSY[0]=False; mod_audit(by,"push finished: %d delivered, %d expired, %d failed"%(ok,gone,failed))
def push_send(req,by):
    if isinstance(req.get("savePreset"),dict):
        err=push_preset_save(req["savePreset"],by); return err,None if err else {"presets":push_presets()}
    if req.get("deletePreset"):
        push_preset_delete(req["deletePreset"],by); return None,{"presets":push_presets()}
    topic=req.get("topic")
    if topic not in PUSH_TOPICS: return "Pick what kind of message this is.",None
    title=str(req.get("title") or "").strip()[:60]; text=str(req.get("text") or "").strip()[:200]; url=str(req.get("url") or "/play/").strip()[:200]
    if "{players}" in title+text: n=str(push_online_count()); title=title.replace("{players}",n)[:60]; text=text.replace("{players}",n)[:200]
    if not title or not text: return "Write a title and a message.",None
    if not re.match(r"^/[A-Za-z0-9_./?=&#%-]*$",url) or url.startswith("//"): return "The link must be a path on this site, such as /play/.",None
    if push_public_key() is None: return "Push is not installed on this server yet.",None
    if PUSH_BUSY[0]: return "A message is still being sent. Wait a moment.",None
    n=sum(1 for r in push_read(PUSH_SUBS,{}).values() if push_wants(r,topic))
    if not n: return "Nobody has turned on %s notifications yet."%PUSH_TOPICS[topic],None
    PUSH_BUSY[0]=True; rec={"t":int(time.time()),"by":by,"topic":topic,"title":title,"text":text,"url":url,"to":n}
    with LOCK:
        hist=push_read(PUSH_SENT,[]); hist.append(rec); push_write(PUSH_SENT,hist[-100:])
    mod_audit(by,"push (%s) to %d: %s"%(topic,n,title))
    threading.Thread(target=push_deliver,args=(rec,title,text,url,by,topic),daemon=True).start()
    return None,{"to":n}
PUSH_AUTO=os.path.join(PUSH,"auto.jsonl"); PUSH_AUTO_GAP={"invasions":300}; PUSH_AUTO_LAST={}
def push_auto_loop():
    """The districts queue messages in a file (a Cog invasion has begun); send each as a push, at most one per kind every few minutes."""
    while True:
        time.sleep(5)
        try:
            if not os.path.exists(PUSH_AUTO): continue
            work=PUSH_AUTO+".work"; os.replace(PUSH_AUTO,work)
            lines=open(work).read().splitlines(); os.remove(work)
            for ln in lines[:20]:
                try: e=json.loads(ln)
                except ValueError: continue
                topic=e.get("topic")
                gap=PUSH_AUTO_GAP.get(topic)
                if gap is None: continue
                now=time.time()
                if now-PUSH_AUTO_LAST.get(topic,0)<gap: continue
                err,_=push_send({"topic":topic,"title":e.get("title"),"text":e.get("text"),"url":e.get("url") or "/play/"},"auto")
                if not err: PUSH_AUTO_LAST[topic]=now
        except Exception: pass
class H(http.server.BaseHTTPRequestHandler):
    def reply(self,code,msg,token=None):
        try:
            self.send_response(code)
            if token: self.send_header("X-TTA-Token",token); self.send_header("Cache-Control","no-store")
            self.end_headers(); self.wfile.write(msg.encode())
        except (BrokenPipeError, ConnectionResetError):
            pass
    def reply_json(self,code,obj):
        try:
            b=json.dumps(obj).encode(); self.send_response(code); self.send_header("Content-Type","application/json")
            self.send_header("Cache-Control","no-store"); self.end_headers(); self.wfile.write(b)
        except (BrokenPipeError, ConnectionResetError):
            pass
    def mod_session(self):
        a=self.headers.get("Authorization","")
        return mod_user(a[7:]) if a.startswith("Bearer ") else None
    def do_GET(self):
        path=self.path.split("?")[0]
        if path in ("/mod","/mod/"):
            try: page=open(MOD_PAGE,"rb").read()
            except OSError: return self.reply(404,"")
            self.send_response(200); self.send_header("Content-Type","text/html; charset=utf-8"); self.send_header("Cache-Control","no-store")
            self.send_header("X-Frame-Options","DENY"); self.send_header("Referrer-Policy","no-referrer"); self.end_headers(); return self.wfile.write(page)
        if path=="/mod/api/state":
            by=self.mod_session()
            if not by: return self.reply_json(401,{"error":"Sign in again."})
            return self.reply_json(200,dict(mod_state(),you=by))
        if path in ("/mod/api/accounts","/mod/api/reports","/mod/api/items"):
            if not self.mod_session(): return self.reply_json(401,{"error":"Sign in again."})
            return self.reply_json(200,{"accounts":mod_accounts,"reports":mod_reports,"items":mod_items}[path.rsplit("/",1)[1]]())
        if path=="/push/key":
            k=push_public_key()
            return self.reply_json(200 if k else 503,{"key":k} if k else {"error":"Push is not installed on this server yet."})
        if path=="/mod/api/push":
            if not self.mod_session(): return self.reply_json(401,{"error":"Sign in again."})
            return self.reply_json(200,push_state())
        if path=="/mod/api/chat":
            by=self.mod_session()
            if not by: return self.reply_json(401,{"error":"Sign in again."})
            err,res=mod_chat(urllib.parse.parse_qs(self.path.split("?",1)[1] if "?" in self.path else ""),by)
            return self.reply_json(400 if err else 200,{"error":err} if err else res)
        if path=="/mod/api/toon":
            by=self.mod_session()
            if not by: return self.reply_json(401,{"error":"Sign in again."})
            q=dict(x.split("=",1) for x in self.path.split("?",1)[-1].split("&") if "=" in x)
            try: avId=int(q.get("avId","0"))
            except ValueError: avId=0
            err,toon=mod_toon(avId,by) if avId else ("Pick a toon.",None)
            return self.reply_json(400 if err else 200,{"error":err} if err else toon)
        if path=="/mod/api/result":
            if not self.mod_session(): return self.reply_json(401,{"error":"Sign in again."})
            q=dict(x.split("=",1) for x in self.path.split("?",1)[-1].split("&") if "=" in x)
            return self.reply_json(200,mod_result(q.get("id","")))
        self.reply(404,"")
    def do_POST(self):
        n=int(self.headers.get("Content-Length","0")); raw=self.rfile.read(n); body=raw.decode("utf-8","replace") if n<4096 else ""
        ip=self.headers.get("X-Forwarded-For") or self.client_address[0]
        if self.path=="/mod/api/login":
            keys=("mod-ip:"+ip,)
            if throttled(keys): return self.reply_json(429,{"error":"Too many tries. Try again in an hour."})
            err,u=auth(body) if ":" in body and body.split(":",1)[0].strip().lower() in load()["users"] else ("No.",None)
            if err or not u or not u.get("admin"):
                note_fail(keys); return self.reply_json(403,{"error":"That account can't use the moderator panel."})
            name=body.split(":",1)[0].strip().lower(); mod_audit(name,"signed in from "+ip)
            return self.reply_json(200,{"token":mod_token(name),"name":name})
        if self.path=="/push/subscribe":
            err=push_subscribe(body,ip); return self.reply_json(400 if err else 200,{"error":err} if err else {"ok":True})
        if self.path=="/push/unsubscribe":
            push_unsubscribe(body); return self.reply_json(200,{"ok":True})
        if self.path=="/mod/api/push":
            by=self.mod_session()
            if not by: return self.reply_json(401,{"error":"Sign in again."})
            try: req=json.loads(body)
            except ValueError: return self.reply_json(400,{"error":"Bad request."})
            err,res=push_send(req,by)
            return self.reply_json(400 if err else 200,{"error":err} if err else res)
        if self.path=="/mod/api/action":
            by=self.mod_session()
            if not by: return self.reply_json(401,{"error":"Sign in again."})
            try: req=json.loads(body)
            except ValueError: return self.reply_json(400,{"error":"Bad request."})
            err,res=mod_action(req,by)
            return self.reply_json(400 if err else 200,{"error":err} if err else res)
        if self.path=="/auth":
            who=body.split(":",1)[0].strip().lower()
            if ip_banned(ip) and not (load()["users"].get(who) or {}).get("admin"): return self.reply(403,ip_ban_notice(ip))
            err,u=auth(body)
            if err: return self.reply(403,err)
            note_ip(who,ip)
            return self.reply(200,"ok" if u.get("rec") else "setup",play_token(who,u))
        if self.path=="/auth/token":          # sign in again with the saved token instead of the password; hands back a fresh one
            who=play_user(body)
            if not who: return self.reply(403,token_ban(body) or "Please sign in again.")
            u=load()["users"].get(who) or {}
            if ip_banned(ip) and not u.get("admin"): return self.reply(403,ip_ban_notice(ip))
            note_ip(who,ip)
            return self.reply(200,"ok" if u.get("rec") else "setup",play_token(who,u))
        if self.path=="/setrecovery":
            err=set_recovery(body); return self.reply(403 if err else 200,err or "ok")
        if self.path=="/recover":
            err=recover(body,ip); return self.reply(403 if err else 200,err or "ok")
        if self.path=="/__sharelog":
            code,text=share_log(ip,raw,self.headers.get("X-Log-Name"),self.headers.get("X-Log-Note")); return self.reply(code,text)
        if self.path=="/__log":
            # a test session (page opened with ?log=1): keep what the game prints, with the time and the device's address
            return self.reply(204 if client_log(ip,body) else 429,"")
        name=re.sub(r"[^A-Za-z0-9_.-]","_",self.path.strip("/") or "log")
        with open(os.path.join(D,name+(".png" if name.startswith("shot") else ".txt")),"wb") as f: f.write(raw)
        self.reply(200,"ok")
    def log_message(self,*a): pass
threading.Thread(target=sweep_bans,daemon=True).start()
threading.Thread(target=push_auto_loop,daemon=True).start()
http.server.ThreadingHTTPServer(("0.0.0.0",7381),H).serve_forever()
