import feedparser
import requests
import yaml
import time
import hashlib
from datetime import datetime
from xml.etree import ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


class StatusMonitor:
    def __init__(self, name, url):
        self.name = name
        self.url = url
        self.seen = set()
        self.etag = self.last_modified = None
        self.last_hash = None
    
    def check_for_updates(self, initial_load=True):
        headers = {}
        if self.etag:
            headers['If-None-Match'] = self.etag
        if self.last_modified:
            headers['If-Modified-Since'] = self.last_modified
        
        try:
            r = requests.get(self.url, headers=headers, timeout=10)
            if r.status_code == 304:
                print(f"[{datetime.now():%H:%M:%S}] [{self.name}] No new updates (etag cache hit)")
                return []
            

            content_hash = hashlib.md5(r.content).hexdigest()
            if content_hash == self.last_hash:
                print(f"[{datetime.now():%H:%M:%S}] [{self.name}] No new updates (content hash match)")
                return []
            
            self.last_hash = content_hash
            self.etag = r.headers.get('ETag')
            self.last_modified = r.headers.get('Last-Modified')
            feed = feedparser.parse(r.content)
        except Exception as e:
            print(f"[{self.name}] Error: {e}")
            return []
        
        updates = []
        for entry in feed.entries:
            eid = f"{entry.get('id','')}{entry.get('published','')}"
            if eid not in self.seen:
                self.seen.add(eid)
                if not initial_load:
                    updates.append(self._parse(entry))
        
        if not updates and not initial_load:
            print(f"[{datetime.now():%H:%M:%S}] [{self.name}] No new updates")
        return updates
    
    def _parse(self, entry):
        try:
            ts = datetime.strptime(entry.published, '%a, %d %b %Y %H:%M:%S %Z').strftime('%Y-%m-%d %H:%M:%S')
        except:
            ts = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        status = "Update"
        components = []
        try:
            root = ET.fromstring(f"<root>{entry.summary}</root>")
            text = ''.join(root.itertext())
            if "Status:" in text:
                status = text.split("Status:")[1].split("<br")[0].strip()
            for li in root.findall('.//li'):
                comp = ''.join(li.itertext()).split('(')[0].strip()
                if comp and comp not in components:
                    components.append(comp)
        except:
            pass
        
        return {
            'provider': self.name,
            'time': ts,
            'title': entry.title,
            'status': status,
            'components': components[:3],
            'link': entry.link
        }


def load_config(path="config.yaml"):
    p = Path(path)
    if not p.exists():
        default = {
            'interval': 10,
            'providers': [{'name': 'OpenAI', 'url': 'https://status.openai.com/feed.rss'}]
        }
        p.write_text(yaml.dump(default))
        print(f"Created {path}")
        return default
    return yaml.safe_load(p.read_text())


def print_update(u):
    print(f"\n{'='*70}\n[{u['time']}] [{u['provider']}] {u['status'].upper()}")
    print(f"Title: {u['title']}")
    if u['components']:
        print(f"Services: {', '.join(u['components'])}")
    print(f"Link: {u['link']}\n{'='*70}")


def main():
    cfg = load_config()
    monitors = [StatusMonitor(p['name'], p['url']) for p in cfg['providers']]
    interval = cfg.get('interval', 10)
    
    print(f"Monitoring {len(monitors)} providers (interval: {interval}s)\n")
    

    with ThreadPoolExecutor(max_workers=10) as ex:
        ex.map(lambda m: m.check_for_updates(initial_load=True), monitors)
    
    for m in monitors:
        print(f"  {m.name}: {len(m.seen)} entries")
    print("\nMonitoring...\n")
    

    try:
        while True:
            with ThreadPoolExecutor(max_workers=10) as ex:
                results = ex.map(lambda m: m.check_for_updates(initial_load=False), monitors)
                for updates in results:
                    for u in updates:
                        print_update(u)
            time.sleep(interval)
    except KeyboardInterrupt:
        print(f"\nStopped. Tracked {sum(len(m.seen) for m in monitors)} entries.")


if __name__ == "__main__":
    main()