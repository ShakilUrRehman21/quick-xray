"""Exercise the actual upload endpoint in an isolated database, without editing orders."""
from contextlib import contextmanager
from dataclasses import dataclass
from io import BytesIO
import json
import os
from pathlib import Path
import sys
import time

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]

PLATFORMS = {'Blinkit':'blinkit', 'Zepto':'zepto', 'Instamart':'swiggy', 'Swiggy Food':'swiggy'}


@dataclass
class Case:
    service: str
    receipt: str
    date: str | None
    items: list
    fees: tuple
    total: float
    review: bool = False
    source: str = 'generated'
    month_day: str | None = None


def existing():
    milk, salt = 'Amul Taaza Milk 500 ml', 'Tata Salt 1 kg'
    bread, curd = 'Britannia Brown Bread 400 g', 'Mother Dairy Curd 400 g'
    # Manually transcribed from the project PDFs, including the scanned copies.
    cases = [
        ('Blinkit','BLK', '10-12',2,56,1,28,bread,1,45,(4,15,0,0,10),138),
        ('Zepto','ZEP', '10-18',2,58,1,27,curd,1,42,(6,0,0,0,0),133),
        ('Instamart','SWG', '11-06',1,30,2,58,bread,1,47,(7,20,12,0,8),166),
        ('Blinkit','BLK', '11-20',2,60,1,30,curd,1,45,(5,10,0,0,0),150),
        ('Zepto','ZEP', '12-08',1,31,1,31,bread,2,96,(6,15,0,0,12),167),
        ('Instamart','SWG', '12-16',2,62,1,32,curd,2,90,(7,20,0,0,5),216),
    ]
    for i,(service,prefix,date,q,m,n,s,third,k,t,fees,total) in enumerate(cases,1):
        path = next((ROOT/'fixtures/pdf').glob(f'{i:02d}_*.pdf'))
        yield Case(service,f'{prefix}-DEMO-2600{i}','2026-'+date,
                   [(milk,q,m),(salt,n,s),(third,k,t)],fees,total,i==6,'project'), path.read_bytes()
    for i,(service,prefix,q,m,n,s,h,total) in enumerate([
            ('Blinkit','BLK',2,64,1,32,5,101),('Zepto','ZEP',1,33,2,64,6,103),
            ('Instamart','SWG',1,35,1,33,7,85)],1):
        path = next((ROOT/'fixtures/images').glob(f'{i:02d}_*'))
        yield Case(service,f'{prefix}-IMAGE-2600{i}','2026-12-20',
                   [(milk,q,m),(salt,n,s)],(h,0,0,0,0),total,i==3,'project'), path.read_bytes()


def render(lines, variant):
    font = ImageFont.truetype(str(Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'/
                                  ('segoeui.ttf' if variant%2 else 'arial.ttf')), 25)
    image = Image.new('RGB', (800, 100+len(lines)*55), 'white')
    draw = ImageDraw.Draw(image)
    for i,line in enumerate(['SYNTHETIC TEST ONLY', *lines]):
        left, _, right = line.partition('\t')
        draw.text((28,18+i*55),left,fill='#383838',font=font)
        draw.text((770,18+i*55),right,anchor='ra',fill='#383838',font=font)
    if variant in (2,5):
        image = image.resize((560,round(image.height*.7)),Image.Resampling.LANCZOS)
    if variant == 4:
        image = image.rotate(.9,fillcolor='white',resample=Image.Resampling.BICUBIC)
    buf = BytesIO()
    image.save(buf,('PNG','JPEG','WEBP')[variant%3],quality=78)
    return buf.getvalue()


def generated():
    for index,service in enumerate(PLATFORMS):
        food = service == 'Swiggy Food'
        for i in range(6):
            receipt = str(7500342000 + 100*index + i)
            brand = {'Instamart':'Swiggy Instamart','Swiggy Food':'Swiggy'}.get(service,service)
            lines = [brand, f'Order Id: {receipt}','Order Date: 15-Nov-2025']
            products = (['Veg Kathi Roll','Mango Lassi','Dahi Tikki'] if food else
                        ['Ragi Flakes 250 g','Fresh Pears 1 kg','Lime Soda 300 ml'])
            items = [(name,j+1,(j+1)*(47+i+11*j)) for j,name in enumerate(products[:1+i%3])]
            if food:
                lines += ['Order delivered to Home','BILL DETAILS']
            if service == 'Zepto' and i%2 == 0:
                lines += ['Product  Qty  Rate  Amount']
                lines += [f'{name}  {q}  {price/q:.2f}  {price:.2f}' for name,q,price in items]
            else:
                lines += [f'{name} x {q}\t{price:.2f}' for name,q,price in items]
            sub = sum(t for _,_,t in items)
            handling, delivery, surge, tax, off = (15 if food else 6, 0 if i%2 else 12,
                                                  7 if i in (2,4) else 0, 3.5, 10)
            lines += [f'Item Total\t{sub:.2f}']
            lines += ['Restaurant Packaging\t5.00','Platform fee with GST\t10.00'] if food else ['Handling fee\t6.00']
            lines += ['Delivery Fee | 1.8 kms\t35 FREE' if not delivery else 'Delivery Fee | 1.8 kms\t12.00']
            if surge:
                lines += ['Rain Surge Fee\t7.00']
            total = sub+handling+delivery+surge+tax-off+(10 if i==5 else 0)
            lines += ['Taxes\t3.50','Discount Applied\t-10.00', f'Bill Total\t{total:.2f}']
            yield Case(service,receipt,'2025-11-15',items,(handling,delivery,surge,tax,off),total,i==5), render(lines,i)


def grocery_variants():
    """Cross the same grocery baskets with table and quantity-marker layouts."""
    for index, service in enumerate(('Blinkit', 'Zepto')):
        for i, variant in enumerate((0, 2, 3, 4)):
            receipt = str(6192187000 + index * 10 + i)
            quantity = 2 + i
            items = [('Oat Cookies 180 g', quantity, quantity * (23.75 + i)),
                     ('Mint Soap 75 g', 2, 2 * (51.25 + i))]
            subtotal = sum(total for _, _, total in items)
            lines = [service, 'Order Id: ' + receipt, 'Order Date: 08-Apr-2025']
            if (index + i) % 2:
                lines.append('Product  Qty  Rate  Amount')
                lines.extend(f'{name}  {q}  {t/q:.2f}  {t:.2f}' for name, q, t in items)
            else:
                lines.extend(f'{name} x {q}\t{t:.2f}' for name, q, t in items)
            lines += [f'Subtotal\t{subtotal:.2f}', 'Handling fee\t8.00', 'Delivery Fee\t15.00',
                      'Taxes\t4.50', 'Discount Applied\t-12.00', f'Grand Total\t{subtotal+15.50:.2f}']
            yield Case(service, receipt, '2025-04-08', items, (8, 15, 0, 4.5, 12),
                       subtotal + 15.50, source='grocery'), render(lines, variant)


def replays():
    # Re-render only the visible billing fields. No original IDs or addresses.
    for i in range(2):
        receipt = str(8400021900+i)
        lines = [f'ORDER #{receipt}', 'Delivered, 1 item',
                 'Order delivered on May 19, 2:18 PM' if i else 'Order delivered on October 23, 9:54 PM',
                 'BILL DETAILS']
        if i:
            lines += ['Steam Momos Chicken x 1\t₹248','10 Pcs','Item Total\t₹248',
                      'Platform fee with GST\t₹11.80','Discount Applied (SWIGGYIT)\t-₹120',
                      'Delivery Fee with GST | 0.7 kms\t₹6','Taxes\t₹6.40','Paid Via Cash    Bill Total\t₹152']
            items, fees, total = [('Steam Momos Chicken (10 Pcs)',1,248)],(11.8,6,0,6.4,120),152
        else:
            lines += ['Blue Berry Cheesecake Slice x 1\t₹199','Item Total\t₹199',
                      'Restaurant Packaging\t₹10','Platform fee with GST\t₹17.98',
                      'Discount Applied (TREATIFY)\t-₹159.20','Delivery Fee (FREE with Swiggy One) | 1.6 kms\t45 FREE',
                      'Taxes\t₹3.49','Paid Via Cash    Bill Total\t₹71']
            items, fees, total = [('Blue Berry Cheesecake Slice',1,199)],(27.98,0,0,3.49,159.2),71
        lines += ['ALL CONVERSATION THREADS','Payment and billing related query']
        yield Case('Swiggy Food',receipt,None,items,fees,total,True,'replay',
                   '05-19' if i else '10-23'),render(lines,0)


def run(client,case,content):
    expected = PLATFORMS[case.service]
    filename = 'upload.pdf' if content.startswith(b'%PDF') else 'upload.img'
    files = {'file':(filename,content,'application/octet-stream')}
    start = time.monotonic()
    response = client.post('/upload', files=files)
    auto = response.status_code == 200 and response.json()['order']['platform'] == expected
    status = response.status_code
    if status == 422:
        response = client.post('/upload', params={'platform':expected}, files=files)
    order = response.json()['order'] if response.status_code == 200 else None
    return dict(case=vars(case), automatic=auto, initial_status=status, status=response.status_code,
                order=order, seconds=round(time.monotonic()-start,2))


@contextmanager
def benchmark_client():
    """Only run in a dedicated benchmark process, with an ephemeral ledger."""
    from unittest.mock import patch
    from fastapi.testclient import TestClient

    with patch.dict(os.environ, DB_PATH=":memory:"):
        sys.path.insert(0, str(ROOT / 'backend'))
        try:
            import main
            import db
        finally:
            sys.path.pop(0)
        if db.get_db_path() != ":memory:":
            raise RuntimeError("Benchmark requires a disposable ledger")
        db.reset_memory_connection()
        try:
            with TestClient(main.app, raise_server_exceptions=False) as client:
                yield client
        finally:
            db.reset_memory_connection()


if __name__ == '__main__':
    folder = ROOT/'ml/data/platform'
    folder.mkdir(parents=True,exist_ok=True)
    with benchmark_client() as client:
        for case,content in (*replays(), *existing(), *generated(), *grocery_variants()):
            result = run(client,case,content)
            (folder/(case.receipt+'.json')).write_text(json.dumps(result))
            print(case.service,case.receipt,result['initial_status'],result['status'],result['seconds'],flush=True)
