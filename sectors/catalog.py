"""Official issuer rosters + TPEx business-chain membership. Independent of quotes."""
from collect import *
from collections import defaultdict,Counter
import html
BASE=Path(__file__).resolve().parent
IC='https://ic.tpex.org.tw/introduce.php?ic='
ROSTER={'L':OA+'opendata/t187ap03_L','O':OP+'mopsfin_t187ap03_O'}
NAMES=dict(zip('01 02 03 04 05 06 08 09 10 11 12 14 15 16 17 18 20 21 22 23 24 25 26 27 28 29 30 31 32 33 35 36 37 38'.split(),'水泥工業 食品工業 塑膠工業 紡織纖維 電機機械 電器電纜 玻璃陶瓷 造紙工業 鋼鐵工業 橡膠工業 汽車工業 建材營造 航運業 觀光餐旅 金融保險業 貿易百貨 其他 化學工業 生技醫療業 油電燃氣業 半導體業 電腦及週邊設備業 光電業 通信網路業 電子零組件業 電子通路業 資訊服務業 其他電子業 文化創意業 農業科技 綠能環保 數位雲端 運動休閒 居家生活'.split()))
FALLBACK=dict(zip(NAMES,[28,30,28,36,19,17,28,28,28,28,38,29,27,30,26,30,0,28,25,39,41,34,21,14,35,33,31,35,37,30,39,31,37,30]))
CHAINS=dict(zip('D000 C100 C200 C300 C400 A300 A200 A100 AB10 AB20 E000 AD10 5100 5200 5300 5400 5500 5600 5700 5800 4100 6000 R300 J000 I000 K000 F000 G000 H000 L000 B000 1000 M000 N000 O000 P000 2000 Q000 3000 R000 S000 T000 U000 V000 W000 Y000 X000'.split(),'半導體 製藥 醫療器材 食品生技 再生醫療 電動車 LED照明 太陽能 汽電共生 風力發電 能源元件 智慧電網 區塊鏈 金融科技 人工智慧 雲端運算 資通訊安全 大數據 體驗科技 運動科技 太空衛星 自動化 電子商務 被動元件 通信網路 連接器 電腦周邊 平面顯示器 觸控面板 印刷電路板 休閒娛樂 水泥 食品 石化塑橡膠 紡織 電機機械 造紙 鋼鐵 汽車 軟體服務 建材營造 交通運輸 金融 貿易百貨 油電燃氣 文化創意 其他'.split()))
THEMES='NVIDIA供應鏈|AMD供應鏈|Apple供應鏈|Tesla供應鏈|SpaceX供應鏈|Google TPU|Amazon AWS|Microsoft Azure|Meta供應鏈|AI Agent|AI PC|AI手機|AI資料中心|HBM|DDR4|DDR5|NAND Flash|800G|1.6T|CPO|矽光子|光進銅退|先進封裝|玻璃基板|人形機器人|無人機|低軌衛星|核能|資安|量子運算|數位雲端|邊緣運算|高速傳輸|缺電概念|漲價題材|人工智慧|電動車|太陽能|風力發電|智慧電網|大數據|電商|金融科技|雲端運算|機器人|太空衛星|工業電腦|高速運算|液冷|電子紙|儲能|DRAM'.split('|')
TAG={'5300':35,'5400':43,'5500':28,'5600':40,'4100':45,'A300':36,'A100':37,'AB20':38,'AD10':39,'5200':42,'R300':41}
# Explicit research focus, separate from legal industry and customer evidence.
FOCUS={
43:'1437 6901 7777',
44:'6957 8342',
45:'2496 5481 8437',
29:'2724 6655 5604 1435 2348 6881 8426 8466 9940 8444',
42:'8411 8421 8481 8488 9905 9907 9939 8354',
36:'4430 1342 5450 8404 8916 9938 9944',
27:'1443 2904',
30:'4154 6199 1516 6914 7855 7874 9925',
28:'8935 1584 2221 6585 9927',
37:'8442 6464',
38:'9942 5276',
19:'6904 4556 2395 6414 6166 6579 3022 8050 8234 3088 1590 2464 6125',
1:'2330 2303 5347 6770 3105 8086 3707 2342',
3:'3443 3661 3035 3529 6533 6643 8227 7749',
4:'3131 3583 3413 6187 6640 6937 6196 6139 2404 5536 6691 3402 6613 6667 6725 7703 7769 7734 3680 1560 3587 3289 6830 5443 6953 6788 6532 6208 8028',
5:'6488 6182 3532 3016 5483 4749 1785 5234 7768 2338 8028 6823',
6:'3711 2449 6239 2441 6257 3264 8150 6147 2329 6515 6223 6510 6683 3374 6271 2369 3265 8110 8131 8162 6451 6525 2351 6548',
7:'2317 2382 3231 6669 2356 3706 2376 2357 2324 4938 8210 2059 3013 6584 3693 6933 7711',
8:'3017 3324 2421 3653 3483 3338 6230 6831 6591 6275 3071',
9:'2313 2368 3044 4958 5469 3715 2355 2367 2316 5439 6269 6153 8213 4927 6191 8155',
10:'3037 8046 3189',
11:'2383 6274 6213 6672 1815 5340 5475 8358 4989 8039 8291',
12:'2408 2344 2337 8299 2451 3260 4967 8271 5289 6531 5351 3006 3135 4973 8088 6485',
13:'3081 3163 3363 3234 4979 4977 4908 6442 3450 6426 6530 6588 7717 8011 4903 2455 3684',
14:'2345 5388 3596 6285 3380 3704 3558',
15:'3491 7812 3138 3419',
16:'2308 2301 6282 6412 3015 6409 3617 6203 2420 3078 2457 3043 3628 3211 6781 6121 4931 8109',
17:'1503 1513 1514 1519 2371 1605',
18:'2049 4585 4576 4583 1597 4540 2359 8374 6215',

20:'2327 2492 3026 2375 2472 2478 2428 3357 6449 6173',
21:'2409 3481 3008 3406 8069 3714 6854 6176 6116',
22:'8937 2258 2237 4590 6988 4739 4721 5227',
23:'2634 2630 2645 8033 4572 4541 8222 3004 6753 2208 5222 6829',
24:'3576 6443 6244 6477 4934 3691 6873 7740 4582',
26:'6958 5871 9941 6592',
32:'3533 3023 3665 3605 3526 6197 3217 6279 6205 6715',
40:'2412 3045 4904 6561 7901'}
EXTRA={'6901':[25],'7777':[26],'6199':[34],'8442':[36],'8937':[38],'9902':[29],'2330':[6,13],'2308':[8,22,24],'2301':[8],'2317':[22],'2382':[34],'3231':[34],'2356':[34],'2357':[34],'2376':[34],'2345':[7],'3711':[13],'4958':[10],'3037':[9],'8046':[9],'6285':[15],'2313':[15],'1802':[11],'2049':[19],'2454':[3],'6239':[12],'6770':[12],'3718':[23],'8033':[25],'8299':[2],'1560':[5],'3653':[6]}
DESCRIPTORS={}
for g,ids in FOCUS.items():
    for c in ids.split():DESCRIPTORS.setdefault(c,g)
for line in '''2330 先進製程、晶圓代工與CoWoS封裝
2303,5347 成熟製程晶圓代工
2454 行動與智慧裝置SoC設計
3034 顯示驅動IC與系統單晶片
2379 通訊網路及多媒體IC
3443,3661,3035 ASIC設計與量產服務
3529,6533,6643 矽智財授權
3711 封裝測試與電子製造服務
6223,6510,6515,6683 探針卡或測試介面
2317,2382,3231,2356,6669,3706,2376,2357,2324,4938 伺服器及系統整合
2059,6584 伺服器滑軌
3013,8210,3693 機殼與機構件
3017,3324,3483 風冷及液冷散熱模組
2421 風扇與散熱系統
3653 均熱與精密金屬零件
3037,8046,3189 IC載板
2383,6274,6213,6672 銅箔基板
8358,4989 銅箔
1815,5340,5475 玻璃纖維材料
2344 特殊型DRAM及快閃記憶體
2408 DRAM製造
2337 NOR與NAND快閃記憶體
8299 NAND控制晶片及儲存方案
3260,2451,4967,8271,5289 記憶體及儲存模組
3363 光纖陣列及光連接器
3163 光纖被動元件
3081 雷射與光電磊晶
2345 網路交換器
3491 微波與衛星通訊元件
7812 毫米波與相控陣天線
2308 電源轉換、散熱及自動化
1503,1513,1514,1519 輸配電設備
4585 協作機器人
2049 線性滑軌、滾珠螺桿與機器人
4576 線性馬達與精密定位
4583 精密減速機
2634 飛機製造與維修
2630,2645 飛機維修
8033 無人載具及遙控模型
6753,2208 船舶設計及建造
8069 電子紙顯示
6488,3532,6182 半導體矽晶圓
2404,6139,6196,5536,6691,3402,6613 廠務工程及設備整合'''.splitlines():
    ids,s=line.split(' ',1)
    for c in ids.split(','):DESCRIPTORS['p'+c]=s

def roles(page):
    groups=re.split(r'<div id="companyList_[^"]+" title="([^"]+)"[^>]*>',page)[1:]
    out=defaultdict(list)
    for name,block in zip(groups[::2],groups[1::2]):
        for code in re.findall(r'company_basic\.php\?stk_code=([1-9]\d{3})["&]',block):
            title=html.unescape(name).strip()
            if title not in out[code]:out[code].append(title)
    if not out:raise ValueError('no company roles')
    return dict(out)
def roster(rows,m):
    out={}
    for r in rows:
        def item(a,b):return str(r[a if m=='L' else b]).strip()
        c=item('公司代號','SecuritiesCompanyCode')
        n=item('公司簡稱','CompanyAbbreviation')
        ind=item('產業別','SecuritiesIndustryCode').zfill(2)
        if not CODE.fullmatch(c) or ind=='91' or '-DR' in n or not n:continue
        market='上櫃' if m=='O' else ('創新板' if re.search('(?:-|KY)創\\*?$',n) else '上市')
        url=item('網址','WebAddress')
        if url.startswith('www.'):url='https://'+url
        d=date(item('出表日期','Date'))
        if d>str(TODAY):raise ValueError('future roster date')
        try:listed=date(item('上市日期','DateOfListing'))
        except ValueError:listed=None
        if listed and listed>str(TODAY):continue
        out[c]=[n,market,ind,item('公司名稱','CompanyName'),num(item('已發行普通股數或TDR原股發行股數','IssueShares')),url if url.startswith(('https://','http://')) else '',d,listed]
    if len(out)<(1000 if m=='L' else 815):raise ValueError('incomplete roster')
    return out
def refresh():
    for m in 'LO':
        p=ARC/('roster'+m+'.json')
        old=load(p,{})
        if old and max(x[6] for x in old.values())>=str(TODAY):continue
        try:
            rows=roster(get(ROSTER[m]),m)
            if old and (len(rows)<len(old)*.99 or min(v[6] for v in rows.values())<max(v[6] for v in old.values())):raise ValueError('stale or incomplete roster')
            save(p,rows)
        except Exception as e:warn(m+' roster',e)
    # Incremental, up to five chain pages per run. Retain last good copy.
    due=sorted((load(ARC/'chains'/(k+'.json'),{}).get('asOf',''),k) for k in CHAINS)
    for age,k in due[:5]:
        if age>str(TODAY-dt.timedelta(days=30)):break
        try:
            p=ARC/'chains'/(k+'.json')
            val=roles(get(IC+k,True))
            if len(val)<.9*len(load(p,{}).get('rows',{})):raise ValueError('chain lost >10%')
            save(p,dict(asOf=str(TODAY),rows=val))
        except Exception as e:warn(k,e)
def link(k,s):
    if s=='其他':return None
    if k=='D000':
        for word,g in [('IP設計',3),('IC設計',2),('IC封裝',6),('IC通路',33),('設備',4),('晶圓製造',41),('導線架',6),('化學品',5),('光罩',5),('基板',5)]: 
            if word in s:return g
    if k=='F000':
        for word,g in [('散熱',8),('電源供應',16),('工業電腦',19),('記憶體',12),('筆記型電腦',34),('桌上型',34),('光學鏡片',21)]:
            if word in s:return g
    if k=='L000':return 9 if '板、' in s or '組裝' in s else (None if '設備' in s else 11)
    if k=='I000':
        return 13 if '光通訊' in s else 40 if '電信服務' in s else 14 if '通訊設備' in s or '網路設備' in s else None
    if k=='6000' and ('機器人' in s or 'AMR' in s):return 18
    if k=='K000' and '連接器' in s:return 32
    if k=='5400' and '冷卻' in s:return 8
    if k=='X000':return {'環保潔能服務產業':39,'文化印刷業':37,'農業科技業':30,'其他電子產品及電子服務產業':35,'特殊照明業':21}.get(s)
    return {'J000':20,'A300':22,'A100':24,'AB20':24,'AD10':17,'E000':24,'S000':29,'U000':26,'T000':27,'C100':25,'C200':25,'C300':25,'C400':25,'R000':31,'6000':19,'M000':30,'O000':36,'3000':38,'Y000':37,'A200':21}.get(k)
def catalog():
    master=[dict(name='待分類',supply='',product='尚無足夠證據',driver='',edge='',peers='',risk='需確認主要業務',key='')]
    for row in (BASE/'industry.txt').read_text().splitlines():
        master.append(dict(zip(['name','product','supply','driver','edge','peers','risk','key'],row.split('|'))))
    rows={};sources={};subs=defaultdict(list)
    for m in 'OL':rows.update(load(ARC/('roster'+m+'.json')))
    for k,label in CHAINS.items():
        snap=load(ARC/'chains'/(k+'.json'),{})
        if not snap:continue
        sources[k]=[label,IC+k,snap['asOf']]
        for c,v in snap['rows'].items():
            for s in v:subs[c].append([k,s])
    evidence=json.loads((BASE/'evidence.json').read_text())
    refs_by_code=load(BASE/'profile_sources.json')
    business=json.loads((BASE/'activity.json').read_text())
    stocks={}
    for c,(name,market,ind,full,shares,url,d,listed) in sorted(rows.items()):
        industry=NAMES.get(ind,'待查核') if ind!='17' or market!='上櫃' else '金融業'
        matches=subs[c]
        base=FALLBACK.get(ind,0)
        groups=list(dict.fromkeys(g for k,s in matches if (g:=link(k,s))))
        main=DESCRIPTORS.get(c)
        if not main:
            # Narrower role replaces only compatible broad industry groups.
            eligible={41:[3,2,6,4,5,12],35:[8,9,11,16,20,32,4,6,18],34:[8,16,19,12],14:[13,40],19:[4,18],21:[24],38:[22],28:[11,5],0:[26,27,30,31,37,39,25,29,35,21]}.get(base,[])
            main=next((g for g in eligible if g in groups),base)
        extra=sorted(set(groups+EXTRA.get(c,[]))-{main})
        matches.sort(key=lambda pair:(link(*pair)!=main,pair[0]!=master[main]['key']))
        product=DESCRIPTORS.get('p'+c) or next((s for k,s in matches if link(k,s)==main or k==master[main]['key'] and s!='其他'),None)
        if not product and matches and matches[0][1]!='其他' and main==0:product=matches[0][1]
        if not product and not main:product=None
        if not product and main and matches and matches[0][1]!='其他' and matches[0][0] not in ('5200','5300','5400','5500','5600','5800','4100','5100','R300'):
            product=CHAINS[matches[0][0]]+' · '+matches[0][1]
        tags={TAG[k] for k,s in matches if k in TAG}
        if ind=='36':tags.add(30)
        if main==18:tags.add(44)
        if any('工業電腦' in s for k,s in matches):tags.add(46)
        if main==15 and c in ('3491','7812'):tags.add(26)
        refs=[]
        for i,(codes,keys,*_) in enumerate(evidence):
            if c in codes.split():refs.append(i);tags.update(keys)
        stocks[c]=dict(n=name,m=market,activity=business.get(c),profile=refs_by_code.get(c),o=industry,full=full,shares=shares,url=url,rosterDay=d,listed=listed,g=main,x=extra,roles=matches,t=sorted(tags),p=product,refs=refs,basis='產品研究' if c in DESCRIPTORS else '價值鏈' if main!=base else '官方產業' if base else '待分類')
    return dict(checked='2026-12-28',stocks=stocks,groups=master,sources=sources,rosters=ROSTER,tags=THEMES,evidence=evidence)
