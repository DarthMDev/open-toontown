"""Writes the AltStore / SideStore source for a release: python make_source.py REPO TAG VERSION IPA ICON OUT

The app's download address is the IPA's asset on that release, so the source always points at the files it describes."""
import datetime
import hashlib
import json
import os
import sys

repo, tag, version, ipa, icon, out = sys.argv[1:7]
base = "https://github.com/%s/releases/download/%s/" % (repo, tag)
latest = "https://github.com/%s/releases/latest/download/" % repo
size = os.path.getsize(ipa)
sha = hashlib.sha256(open(ipa, "rb").read()).hexdigest()
today = datetime.date.today().isoformat()
import plistlib
import zipfile
with zipfile.ZipFile(ipa) as z:    # SideStore refuses an IPA whose build number differs from the source's, so take it from the IPA itself
    plist = [n for n in z.namelist() if n.endswith(".app/Info.plist") and n.count("/") == 2][0]
    info = plistlib.loads(z.read(plist))
    build = str(info["CFBundleVersion"])
    bundle = info["CFBundleIdentifier"]
    minimum_os = info["MinimumOSVersion"]
entry = {"version": version, "buildVersion": build, "date": today, "downloadURL": base + os.path.basename(ipa), "size": size, "sha256": sha,
         "minOSVersion": minimum_os, "localizedDescription": "Version %s." % version}
app = {"name": "Toontown: Anywhere Native", "bundleIdentifier": bundle, "developerName": "lPuffyy", "subtitle": "Optional native iPhone and iPad client",
       "localizedDescription": "Optional native Panda3D client for iPhone and iPad. Browser play or the Home Screen PWA remains recommended "
                               "for most players. This app requires sideloading and periodic signing refresh.\n\n"
                               "Game files download the first time you play. Not affiliated with Disney.",
       "iconURL": latest + os.path.basename(icon), "tintColor": "3a8bf0", "category": "games", "versions": [entry], "version": version,
       "versionDate": today, "downloadURL": entry["downloadURL"], "size": size}
src = {"name": "Toontown: Anywhere Native", "identifier": "com.puffsco.toontownanywhere.native.source.github",
       "subtitle": "Optional native client; browser/PWA recommended",
       "description": "The optional native Toontown: Anywhere app for iPhone and iPad. The game itself downloads from the Toontown: Anywhere server the first time "
                      "you play. Not affiliated with Disney.",
       "website": "https://toontown.puffsco.com/", "iconURL": latest + os.path.basename(icon), "tintColor": "3a8bf0",
       "sourceURL": latest + "altstore-native.json", "apps": [app],
       "news": [{"title": "Version %s" % version, "identifier": "release-%s" % version, "caption": "Version %s." % version, "date": today,
                 "tintColor": "3a8bf0", "notify": False, "appID": bundle}]}
json.dump(src, open(out, "w", encoding="utf8"), indent=2)
print("wrote", out)
