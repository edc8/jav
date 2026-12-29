# coding=utf-8
import re
import json
import random
import string
import requests
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup
from base.spider import Spider

class Spider(Spider):
    def getDependence(self):
        return []
    R_IFRAME = re.compile(r'src=["\'](https?://(?:[^"\'/]*(?:d000d|doood|myvidplay)\.[a-z]+)/e/[a-zA-Z0-9]+)', re.I)
    R_MD5 = re.compile(r"/pass_md5/[^'\"]+")
    R_EXT = re.compile(r"\.(mp4|flv|m3u8)(\?|$)", re.I)

    def init(self, extend=""):
        self.host = 'https://vintagepornfun.com'
        self.session = requests.Session()
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Referer': self.host
        }
        self.session.headers.update(self.headers)
        
        self.sort_conf = {"key": "order", "name": "排序", "value": [
            {"n": "默认", "v": ""},
            {"n": "最新", "v": "date"},
            {"n": "随机", "v": "rand"},
            {"n": "标题", "v": "title"},
            {"n": "热度", "v": "comment_count"}
        ]}

        self.tag_conf = {"key": "tag", "name": "标签", "value": [
            {"n": "全部", "v": ""},
            {"n": "70年代", "v": "70s-porn"},
            {"n": "80年代", "v": "80s-porn"},
            {"n": "90年代", "v": "90s-porn"},
            {"n": "肛交", "v": "anal-sex"},
            {"n": "亚洲", "v": "asian"},
            {"n": "大胸", "v": "big-boobs"},
            {"n": "金发", "v": "blonde"},
            {"n": "经典", "v": "classic"},
            {"n": "喜剧", "v": "comedy"},
            {"n": "绿帽", "v": "cuckold"},
            {"n": "黑人", "v": "ebony"},
            {"n": "欧洲", "v": "european"},
            {"n": "法国", "v": "french"},
            {"n": "德国", "v": "german"},
            {"n": "群交", "v": "group-sex"},
            {"n": "多毛", "v": "hairy-porn"},
            {"n": "跨种族", "v": "interracial"},
            {"n": "意大利", "v": "italian"},
            {"n": "女同", "v": "lesbian"},
            {"n": "熟女", "v": "milf"},
            {"n": "乱交", "v": "orgy"},
            {"n": "户外", "v": "public-sex"},
            {"n": "复古", "v": "retro"},
            {"n": "少女", "v": "teen-sex"},
            {"n": "3P", "v": "threesome"},
            {"n": "老片", "v": "vintage-porn"},
            {"n": "偷窥", "v": "voyeur"}
        ]}

    def getName(self): return "复古片"
    def isVideoFormat(self, url): return bool(url) and ('.m3u8' in url or self.R_EXT.search(url))

    def _fetch(self, url, headers=None):
        try:
            r = self.session.get(url, headers=headers or self.headers, timeout=8)
            r.raise_for_status()
            return BeautifulSoup(r.text, "html.parser")
        except: return None

    def _resolve_myvidplay(self, url):
        try:
            embed = url.replace("/d/", "/e/")
            for d in ['d000d.com', 'doood.com', 'myvidplay.com']:
                if d in embed: embed = embed.replace(d, 'playmogo.com')
            
            host = f"{urlparse(embed).scheme}://{urlparse(embed).netloc}"
            h_req = {"User-Agent": self.headers['User-Agent'], "Referer": self.host}
            
            if not (r := self.session.get(embed, headers=h_req, timeout=8)) or not (m := self.R_MD5.search(r.text)):
                return {'parse': 1, 'url': url, 'header': h_req}
            
            h_req["Referer"] = embed
            prefix = self.session.get(host + m.group(0), headers=h_req, timeout=8).text.strip()
            
            if not prefix.startswith("http"): return {'parse': 1, 'url': url, 'header': h_req}
            
            token = m.group(0).split("/")[-1]
            rnd = ''.join(random.choices(string.ascii_letters + string.digits, k=10))
            return {
                'parse': 0, 'url': f"{prefix}{rnd}?token={token}",
                'header': {'User-Agent': self.headers['User-Agent'], 'Referer': f"{host}/"}
            }
        except: return {'parse': 1, 'url': url, 'header': {'User-Agent': self.headers['User-Agent'], 'Referer': self.host + '/'}}

    def homeContent(self, filter):
        classes = [
            {"type_name": "最新更新", "type_id": "latest"},
            {"type_name": "70年代", "type_id": "70s-porn"},
            {"type_name": "80年代", "type_id": "80s-porn"},
            {"type_name": "亚洲经典", "type_id": "asian-vintage-porn"},
            {"type_name": "欧洲经典", "type_id": "euro-porn-movies"},
            {"type_name": "日本经典", "type_id": "japanese-vintage-porn"},
            {"type_name": "法国经典", "type_id": "french-vintage-porn"},
            {"type_name": "德国经典", "type_id": "german-vintage-porn"},
            {"type_name": "意大利经典", "type_id": "italian-vintage-porn"},
            {"type_name": "经典影片", "type_id": "classic-porn-movies"}
        ]
        
        filters = {item['type_id']: [self.sort_conf, self.tag_conf] for item in classes}
        return {"class": classes, "filters": filters}

    def homeVideoContent(self): 
        return {'list': []}

    def categoryContent(self, tid, pg, filter, extend):
        if tid == "latest":
            url = self.host if pg == "1" else f"{self.host}/page/{pg}/"
        else:
            base = f"{self.host}/category/{tid}"
            url = f"{base}/" if pg == "1" else f"{base}/page/{pg}/"
        
        query_parts = []
        if 'order' in extend and extend['order']:
            query_parts.append(f"orderby={extend['order']}")
        if 'tag' in extend and extend['tag']:
            query_parts.append(f"tag={extend['tag']}")
            
        if query_parts:
            sep = '&' if '?' in url else '?'
            url += sep + '&'.join(query_parts)

        return self._get_list(url, int(pg))

    def _get_list(self, url, page=1):
        videos = []
        if soup := self._fetch(url):
            for item in soup.select('article'):
                if not (a := item.select_one('a[href]')): continue
                
                img = item.select_one('img')
                pic = img.get('data-src') or img.get('src') or ""
                if pic and not pic.startswith('http'): pic = urljoin(self.host, pic)
                
                head = item.select_one('.entry-header')
                rem = item.select_one('.rating-bar')
                
                videos.append({
                    "vod_id": a['href'],
                    "vod_name": head.get_text(strip=True) if head else a.get('title', ''),
                    "vod_pic": pic,
                    "vod_remarks": rem.get_text(strip=True) if rem else ""
                })
        
        return {
            "list": videos, 
            "page": page, 
            "pagecount": page + 1 if videos else page, 
            "limit": 20, 
            "total": 999
        }

    def detailContent(self, ids):
        if not (soup := self._fetch(ids[0])):
            return {'list': [{'vod_id': ids[0], 'vod_name': '复古片', 'vod_pic': '',
                              'vod_play_from': '文艺复兴', 'vod_play_url': 'HD$' + str(ids[0])}]}
        
        meta_img = soup.find('meta', property='og:image')
        meta_desc = soup.find('meta', property='og:description')
        
        embeds = []
        for iframe in soup.select('iframe[src*="/e/"]'):
            src = iframe['src']
            if src not in embeds:
                embeds.append(src)
        if not embeds and (m := self.R_IFRAME.search(str(soup))):
            embeds.append(m.group(1))
        # Byse 优先（可 API 解密直链），Dood 次之，Piq 兜底嗅探
        def rank(u):
            if 'byse' in u or 'filemoon' in u: return 0
            if any(x in u for x in ('d000d', 'doood', 'myvidplay', 'dood')): return 1
            return 2
        embeds.sort(key=rank)
        names = []
        urls = []
        for u in embeds:
            names.append('Byse' if rank(u) == 0 else ('Dood' if rank(u) == 1 else 'Piq'))
            urls.append('HD$' + u)

        return {"list": [{
            "vod_id": ids[0],
            "vod_name": soup.select_one('h1').get_text(strip=True) if soup.select_one('h1') else "",
            "vod_pic": meta_img['content'] if meta_img else "",
            "vod_content": meta_desc['content'] if meta_desc else "",
            "vod_play_from": "$$$".join(names) if names else "文艺复兴",
            "vod_play_url": "$$$".join(urls) if urls else "无资源$#"
        }]}

    def searchContent(self, key, quick, pg="1"):
        return self._get_list(f"{self.host}/page/{pg}/?s={requests.utils.quote(key)}", int(pg))

    def _resolve_byse(self, url):
        # Byse(Filemoon) SPA: POST /api/videos/<code>/embed/playback -> AES-256-GCM 加密 sources
        # 直链 IP 绑定，必须在壳内（用户 IP）解析；失败交壳嗅探 embed 页
        fallback = {'parse': 1, 'url': url, 'header': {'User-Agent': self.headers['User-Agent'], 'Referer': self.host + '/'}}
        try:
            import base64
            m = re.search(r'/e/([A-Za-z0-9]+)', url)
            if not m:
                return fallback
            code = m.group(1)
            origin = f"{urlparse(url).scheme}://{urlparse(url).netloc}"
            hdr = {"User-Agent": self.headers['User-Agent'], "Referer": url,
                   "Origin": origin, "X-Embed-Origin": urlparse(self.host).netloc,
                   "X-Embed-Referer": self.host + '/'}
            # details 拿 direct_base_url（playback 在该域名上）
            bases = [origin]
            try:
                d = self.session.get(f"{origin}/api/videos/{code}/embed/details", headers=hdr, timeout=8).json()
                if d.get('direct_base_url'):
                    bases.insert(0, d['direct_base_url'].rstrip('/'))
            except Exception:
                pass
            for base in bases:
                try:
                    r = self.session.post(f"{base}/api/videos/{code}/embed/playback?pass=loader",
                                          headers=hdr, json={"fingerprint": {}}, timeout=8)
                    if r.status_code != 200:
                        continue
                    pb = r.json().get('playback') or {}
                    def b64u(x):
                        return base64.urlsafe_b64decode(x + "=" * (-len(x) % 4))
                    key = b"".join(b64u(p) for p in pb['key_parts'])
                    iv = b64u(pb['iv'])
                    payload = b64u(pb['payload'])
                    from Crypto.Cipher import AES
                    pt = AES.new(key, AES.MODE_GCM, nonce=iv).decrypt_and_verify(payload[:-16], payload[-16:])
                    data = json.loads(pt.decode('utf-8', 'ignore'))
                    sources = data.get('sources') or []
                    urls = [x.get('url') for x in sources if isinstance(x, dict) and x.get('url')]
                    if urls:
                        return {'parse': 0, 'url': urls[0],
                                'header': {'User-Agent': self.headers['User-Agent'], 'Referer': origin + '/'}}
                except Exception:
                    continue
            return fallback
        except Exception:
            return fallback

    def playerContent(self, flag, id, vipFlags):
        if 'byse' in id or 'filemoon' in id:
            return self._resolve_byse(id)
        if flag == 'myvidplay' or any(x in id for x in ['myvidplay', 'd000d', 'doood', 'dood']):
            return self._resolve_myvidplay(id)
        return {'parse': 1, 'url': id, 'header': {'User-Agent': self.headers['User-Agent'], 'Referer': self.host + '/'}}

    def localProxy(self, params): pass