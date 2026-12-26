"""Deterministic fictional receipt datasets. Labels are generated before running OCR."""
from io import BytesIO
import os
from pathlib import Path
import random

from PIL import Image, ImageDraw, ImageFont

from ml.evaluation.collect_independent import ROOT, collect

MENUS = {
    'delivery': [
        'Paneer Pepper Wrap', 'Corn Cheese Momos', 'Rose Pistachio Shake',
        'Coconut Lime Tart', 'Veggie Rice Bowl', 'Tandoori Mushroom',
        'Garlic Chilli Noodles', 'Mango Cream Slice', 'Masala Lemonade',
        'Double Bean Burger', 'Caramel Banana Cake', 'Sesame Tofu Salad',
        'Pesto Pasta Bowl', 'Spicy Soya Roll', 'Mint Yogurt Dip',
        'Lemon Herb Sandwich', 'Crispy Potato Bites', 'Berry Oat Smoothie',
    ],
    'grocery': [
        'Oat Crackers 200 g', 'Plum Jam 250 g', 'Whole Wheat Loaf',
        'Coconut Milk 400 ml', 'Brown Eggs 6 pcs', 'Frozen Peas 500 g',
        'Black Lentils 1 kg', 'Red Capsicum 2 pcs', 'Pear Juice 1 L',
        'Fresh Mint 50 g', 'Toasted Muesli 350 g', 'Cocoa Powder 100 g',
        'Curry Leaves 25 g', 'Sea Salt 250 g', 'Sweet Corn 300 g',
        'Pearl Millet 500 g', 'Greek Yogurt 90 g', 'Rice Flour 1 kg',
    ]
}


def cases():
    for source, names in MENUS.items():
        for i in range(12):
            rng = random.Random(100 + i)
            items = [(n, rng.randint(1, 3), rng.randint(25, 235))
                     for n in rng.sample(names, 1 + i % 5)]
            subtotal = sum(q*p for _, q, p in items)
            delivery = 0 if i%2 == 0 else 12
            total = subtotal + delivery + 8 - 20
            yield source, i, items, subtotal, delivery, total


def render(source, i, items, subtotal, delivery, total):
    mobile = source == 'delivery'
    font_dir = Path(os.environ.get('WINDIR', 'C:/Windows'))/'Fonts'
    family = ('segoeui' if mobile else 'calibri') if i%2 else 'arial'
    font = ImageFont.truetype(str(font_dir/(family+'.ttf')), 25)
    image = Image.new('RGB', (720, 1340 if mobile else 960), 'white')
    draw = ImageDraw.Draw(image)

    def row(y, left, right=''):
        draw.text((28,y), left, font=font, fill='#343434')
        if right:
            draw.text((690,y), right, font=font, fill='#202020', anchor='ra')

    row(16, 'SYNTHETIC TEST ONLY')
    row(74, 'Order #10500'+str(i), 'Delivered')
    row(125, 'Order date: 12 Oct 2026')
    y = 178
    if mobile:
        row(200, 'Order delivered to Home')
        row(310, 'View refund status')
        y = 440
    row(y, 'BILL DETAILS' if mobile else 'Grocery receipt')
    y += 65
    for n, (name, qty, price) in enumerate(items, 1):
        value = f'{qty*price:.2f}'
        if mobile:
            row(y, f'{name} x {qty}', '\u20b9' + value)
        elif i%3 == 0:
            row(y, f'{n}. {name} x {qty}  {value}')
        else:
            row(y, f'{name}  x {qty}', value)
        y += 52
    draw.line((26,y,692,y), fill='#b2b2b2')
    for field, value in [('Item Total', f'{subtotal:.2f}'), ('Handling fee', '8.00'),
                         ('Discount applied', '-20.00'), ('Delivery fee | 1.8 kms',
                         '35 FREE' if not delivery else '12.00'), ('Bill Total', f'{total:.2f}')]:
        y += 52
        row(y, field, value)
    if mobile:
        row(y+105, 'Payment and billing queries')
    if i%3 == 1:
        image = image.resize((504, int(image.height*.7)), Image.Resampling.LANCZOS)
    elif i%3 == 2:
        image = image.rotate(1.1, resample=Image.Resampling.BICUBIC, fillcolor='white')
    buf = BytesIO()
    image.save(buf, 'PNG' if i%3 == 0 else 'JPEG', quality=72)
    return buf.getvalue()


def fixtures():
    for source,i,items,sub,delivery,total in cases():
        yield f'{source}-{i}', render(source,i,items,sub,delivery,total)
    for path in sorted((ROOT/'fixtures'/'images').glob('0*')):
        yield path.stem, path.read_bytes()


if __name__ == '__main__':
    collect(fixtures())
