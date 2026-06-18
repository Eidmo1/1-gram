from PIL import Image, ImageDraw, ImageFont, ImageFilter
import math
import os

os.makedirs("assets", exist_ok=True)

W, H = 800, 450

def hex_to_rgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))

def draw_3d_bg(draw, w, h, c1, c2):
    for y in range(h):
        r = int(c1[0] + (c2[0]-c1[0]) * y/h)
        g = int(c1[1] + (c2[1]-c1[1]) * y/h)
        b = int(c1[2] + (c2[2]-c1[2]) * y/h)
        draw.line([(0,y),(w,y)], fill=(r,g,b))

def draw_glow_circle(img, cx, cy, r, color, intensity=0.6):
    overlay = Image.new('RGBA', img.size, (0,0,0,0))
    d = ImageDraw.Draw(overlay)
    for i in range(r, 0, -1):
        alpha = int(255 * intensity * (i/r)**2)
        d.ellipse([cx-i, cy-i, cx+i, cy+i], fill=(*color, alpha))
    img.paste(overlay, mask=overlay)

def draw_3d_coin(draw, cx, cy, r, color_top, color_side, color_shade, thickness=18):
    # ظل
    for i in range(10, 0, -1):
        alpha_val = int(30 * i / 10)
        draw.ellipse([cx-r+i+8, cy-int(r*0.35)+thickness+i,
                      cx+r+i+8, cy+int(r*0.35)+thickness+i],
                     fill=(*hex_to_rgb('#000000'), alpha_val) if False else (0,0,0,20))

    # جانب العملة (3D)
    for t in range(thickness, 0, -1):
        shade = tuple(max(0, c - t*4) for c in hex_to_rgb(color_side))
        draw.ellipse([cx-r, cy-int(r*0.35)+t,
                      cx+r, cy+int(r*0.35)+t],
                     fill=shade)

    # وجه العملة
    draw.ellipse([cx-r, cy-int(r*0.35),
                  cx+r, cy+int(r*0.35)],
                 fill=hex_to_rgb(color_top))

    # بريق علوي
    shine_r = int(r * 0.6)
    shine_h = int(r * 0.18)
    draw.ellipse([cx - shine_r, cy - int(r*0.32),
                  cx + shine_r, cy - int(r*0.32) + shine_h],
                 fill=(255, 255, 220, 120) if False else (255,255,220))

    # خط ذهبي داخلي
    draw.ellipse([cx-int(r*0.78), cy-int(r*0.27),
                  cx+int(r*0.78), cy+int(r*0.27)],
                 outline=hex_to_rgb(color_shade), width=3)

def draw_hex_grid(draw, w, h, color, alpha=15):
    size = 30
    for row in range(-1, h//size + 2):
        for col in range(-1, w//size + 2):
            x = col * size * 1.73
            y = row * size * 2
            if col % 2: y += size
            pts = [(x + size*math.cos(math.radians(a)),
                    y + size*math.sin(math.radians(a))) for a in range(0,360,60)]
            draw.polygon(pts, outline=(*hex_to_rgb(color), alpha))

def draw_3d_bar(draw, x, y, w, h, val, max_val, color1, color2):
    fill = int(w * val / max_val)
    # خلفية
    draw.rounded_rectangle([x, y, x+w, y+h], radius=h//2,
                            fill=hex_to_rgb('#1a1a2e'))
    # قيمة
    if fill > 0:
        draw.rounded_rectangle([x, y, x+fill, y+h], radius=h//2,
                                fill=hex_to_rgb(color1))
        # بريق
        draw.rounded_rectangle([x+4, y+3, x+fill-4, y+h//2-1], radius=4,
                                fill=hex_to_rgb(color2))

def draw_3d_card(img, draw, x, y, w, h, color='#1e1e3a', alpha=220):
    card = Image.new('RGBA', img.size, (0,0,0,0))
    cd = ImageDraw.Draw(card)
    r = hex_to_rgb(color)
    cd.rounded_rectangle([x,y,x+w,y+h], radius=20, fill=(*r, alpha))
    # حافة علوية
    cd.rounded_rectangle([x,y,x+w,y+4], radius=20, fill=(255,255,255,30))
    img.paste(card, mask=card)

def make_font(size):
    try:
        return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", size)
    except:
        return ImageFont.load_default()

# ==================== صورة الترحيب ====================
def generate_welcome():
    img = Image.new('RGBA', (W, H), (0,0,0,255))
    draw = ImageDraw.Draw(img)

    draw_3d_bg(draw, W, H, hex_to_rgb('#0d0d1a'), hex_to_rgb('#1a0a2e'))
    draw_hex_grid(draw, W, H, '#4a90e2', 12)

    # توهج مركزي
    draw_glow_circle(img, W//2, H//2-30, 200, hex_to_rgb('#ffd700'), 0.3)

    draw2 = ImageDraw.Draw(img)

    # العملة الكبيرة 3D
    draw_3d_coin(draw2, W//2, H//2-20, 110,
                 '#FFD700', '#B8860B', '#DAA520', thickness=22)

    # رمز الذهب
    f_big = make_font(52)
    f_med = make_font(22)
    f_sm  = make_font(15)

    draw2.text((W//2, H//2-28), "Au", font=f_big, fill='#1a0a2e',
               anchor='mm', stroke_width=2, stroke_fill='#8B6914')

    # بطاقة العنوان
    draw_3d_card(img, draw2, W//2-200, 20, 400, 70, '#0d1b4a', 200)
    draw2 = ImageDraw.Draw(img)
    draw2.text((W//2, 55), "🥇  بوت 1جرام للتعدين", font=make_font(24),
               fill='#FFD700', anchor='mm')

    # بطاقة معلومات
    draw_3d_card(img, draw2, 30, H-130, 340, 100, '#0a2a1a', 200)
    draw2 = ImageDraw.Draw(img)
    draw2.text((50, H-118), "⛏  تعدين كل 12 ساعة", font=f_med, fill='#7fff7f')
    draw2.text((50, H-90),  "💎  حوّل ذهبك إلى TON",  font=f_med, fill='#7fd4ff')
    draw2.text((50, H-62),  "🚀  NFT يعزز سرعة التعدين", font=f_med, fill='#ffb347')

    # نجوم خلفية
    for _ in range(40):
        import random
        sx = random.randint(0, W)
        sy = random.randint(0, H)
        sr = random.randint(1, 3)
        draw2.ellipse([sx-sr, sy-sr, sx+sr, sy+sr], fill=(255,255,255,random.randint(80,200)))

    img = img.convert('RGB')
    img.save('assets/welcome.png', quality=95)
    print("✅ welcome.png")

# ==================== صورة التعدين ====================
def generate_mining():
    img = Image.new('RGBA', (W, H), (0,0,0,255))
    draw = ImageDraw.Draw(img)

    draw_3d_bg(draw, W, H, hex_to_rgb('#0a0a1a'), hex_to_rgb('#1a1000'))
    draw_hex_grid(draw, W, H, '#ffd700', 8)

    # توهج ذهبي
    draw_glow_circle(img, 200, H//2, 180, hex_to_rgb('#ffd700'), 0.35)
    draw2 = ImageDraw.Draw(img)

    # عملات متعددة 3D
    draw_3d_coin(draw2, 195, H//2+10, 95, '#FFD700','#B8860B','#DAA520', 18)
    draw_3d_coin(draw2, 320, H//2+40, 55, '#FFC200','#9A7000','#C8A000', 12)
    draw_3d_coin(draw2, 100, H//2+55, 40, '#FFD040','#A07800','#BFA000', 10)

    draw2.text((195, H//2+2), "Au", font=make_font(40), fill='#1a0800',
               anchor='mm', stroke_width=2, stroke_fill='#8B6000')

    # بطاقة معلومات التعدين
    draw_3d_card(img, draw2, W//2-10, 30, 370, H-60, '#0d1525', 210)
    draw2 = ImageDraw.Draw(img)

    draw2.text((W//2+175, 58), "⛏  التعدين", font=make_font(22), fill='#FFD700', anchor='mm')
    draw2.line([(W//2, 80),(W-30, 80)], fill='#ffd70050', width=1)

    # شريط التقدم
    draw2.text((W//2+10, 100), "دورة التعدين", font=make_font(14), fill='#aaaacc')
    draw_3d_bar(draw2, W//2+10, 120, 340, 18, 280, 340, '#FFD700', '#FFF0A0')
    draw2.text((W-45, 115), "12س", font=make_font(12), fill='#ffaa00')

    items = [
        ("💰 المكافأة الأساسية:", "0.50 جرام", '#7fff7f'),
        ("⚡ تعزيز NFT:",        "× 1.0",      '#ffb347'),
        ("👨‍🏫 بونص المعلم:",      "+0.00 جرام", '#87ceeb'),
        ("🎁 مكافأة مزدوجة:",    "10% احتمال", '#ff9ff3'),
        ("📊 إجمالي المعدّن:",    "2.35 جرام",  '#ffd700'),
    ]
    for i, (label, val, col) in enumerate(items):
        yy = 165 + i*46
        draw_3d_card(img, draw2, W//2+10, yy, 340, 36, '#151530', 180)
        draw2 = ImageDraw.Draw(img)
        draw2.text((W//2+22, yy+10), label, font=make_font(13), fill='#ccccdd')
        draw2.text((W-40,    yy+10), val,   font=make_font(13), fill=col, anchor='ra')

    img = img.convert('RGB')
    img.save('assets/mining.png', quality=95)
    print("✅ mining.png")

# ==================== صورة الرصيد ====================
def generate_balance():
    img = Image.new('RGBA', (W, H), (0,0,0,255))
    draw = ImageDraw.Draw(img)

    draw_3d_bg(draw, W, H, hex_to_rgb('#050d1a'), hex_to_rgb('#0a1a30'))
    draw_hex_grid(draw, W, H, '#00bfff', 10)

    draw_glow_circle(img, W//2, H//2, 220, hex_to_rgb('#00bfff'), 0.2)
    draw2 = ImageDraw.Draw(img)

    # بطاقة رئيسية
    draw_3d_card(img, draw2, 30, 20, W-60, H-40, '#071428', 230)
    draw2 = ImageDraw.Draw(img)

    draw2.text((W//2, 55), "💰  محفظتي", font=make_font(26), fill='#00d4ff', anchor='mm')
    draw2.line([(60, 80), (W-60, 80)], fill='#00bfff40', width=1)

    # رصيد الذهب
    draw_3d_card(img, draw2, 50, 95, W//2-70, 120, '#0a1f10', 220)
    draw2 = ImageDraw.Draw(img)
    draw2.text((60, 110), "🥇 رصيد الذهب", font=make_font(14), fill='#ffd70099')
    draw2.text((60, 138), "2.385640", font=make_font(36), fill='#FFD700')
    draw2.text((60, 185), "جرام", font=make_font(16), fill='#ffd70088')

    # رصيد TON
    draw_3d_card(img, draw2, W//2+20, 95, W//2-70, 120, '#0a1020', 220)
    draw2 = ImageDraw.Draw(img)
    draw2.text((W//2+30, 110), "💎 رصيد TON",  font=make_font(14), fill='#00bfff99')
    draw2.text((W//2+30, 138), "0.002385", font=make_font(36), fill='#00d4ff')
    draw2.text((W//2+30, 185), "TON", font=make_font(16), fill='#00bfff88')

    # إحصائيات
    stats = [
        ("⛏ إجمالي التعدين",   "12.450 جرام",  '#ffd700'),
        ("👥 أرباح الإحالات",   "1.200 جرام",   '#7fff7f'),
        ("📅 سلسلة الأيام",     "7 أيام",        '#ffb347'),
        ("💸 إجمالي المسحوب",   "0.005 TON",     '#87ceeb'),
    ]
    for i, (label, val, col) in enumerate(stats):
        col_n = i % 2
        row_n = i // 2
        sx = 50 + col_n * (W//2 + 10)
        sy = 235 + row_n * 80
        draw_3d_card(img, draw2, sx, sy, W//2-70, 60, '#111130', 200)
        draw2 = ImageDraw.Draw(img)
        draw2.text((sx+12, sy+10), label, font=make_font(13), fill='#aaaacc')
        draw2.text((sx+12, sy+32), val,   font=make_font(18), fill=col)

    img = img.convert('RGB')
    img.save('assets/balance.png', quality=95)
    print("✅ balance.png")

# ==================== صورة NFT ====================
def generate_nft():
    img = Image.new('RGBA', (W, H), (0,0,0,255))
    draw = ImageDraw.Draw(img)

    draw_3d_bg(draw, W, H, hex_to_rgb('#0d0020'), hex_to_rgb('#200010'))
    draw_hex_grid(draw, W, H, '#9b59b6', 10)

    draw2 = ImageDraw.Draw(img)
    draw2.text((W//2, 40), "💎  متجر NFT", font=make_font(28), fill='#e040fb', anchor='mm')
    draw2.line([(40, 68), (W-40, 68)], fill='#9b59b640', width=1)

    nfts = [
        ("⚡ البرونزي", "× 1.5", "5 جرام",  '#cd7f32', '#8B4513', '#3d1a00'),
        ("🥈 الفضي",   "× 2.0", "15 جرام", '#C0C0C0', '#808080', '#1a1a1a'),
        ("🥇 الذهبي",  "× 3.0", "35 جرام", '#FFD700', '#B8860B', '#1a1200'),
        ("💎 الماسي",  "× 5.0", "80 جرام", '#00ffff', '#0080ff', '#000d1a'),
    ]

    card_w = (W - 80) // 4 - 10
    for i, (name, boost, price, col, col2, bg) in enumerate(nfts):
        x = 40 + i * (card_w + 14)
        y = 85

        # بطاقة NFT
        draw_3d_card(img, draw2, x, y, card_w, H-110, bg, 230)
        draw2 = ImageDraw.Draw(img)

        # توهج
        draw_glow_circle(img, x + card_w//2, y + 100, 60, hex_to_rgb(col), 0.4)
        draw2 = ImageDraw.Draw(img)

        # عملة 3D مصغرة
        draw_3d_coin(draw2, x+card_w//2, y+100, 50, col, col2, col, 10)

        draw2.text((x+card_w//2, y+165), name,  font=make_font(13), fill=col,  anchor='mm')
        draw2.text((x+card_w//2, y+192), boost, font=make_font(22), fill='#ffffff', anchor='mm')
        draw2.text((x+card_w//2, y+220), "سرعة التعدين", font=make_font(11), fill='#aaaaaa', anchor='mm')

        # خط فاصل
        draw2.line([(x+15, y+240), (x+card_w-15, y+240)], fill='#ffffff20', width=1)

        draw2.text((x+card_w//2, y+258), "السعر:", font=make_font(12), fill='#888888', anchor='mm')
        draw2.text((x+card_w//2, y+278), price,   font=make_font(16), fill='#FFD700',  anchor='mm')

        # زر شراء
        btn_y = y + H - 175
        draw_3d_card(img, draw2, x+10, btn_y, card_w-20, 34, col2, 220)
        draw2 = ImageDraw.Draw(img)
        draw2.text((x+card_w//2, btn_y+10), "شراء الآن", font=make_font(13), fill='#ffffff', anchor='mm')

    img = img.convert('RGB')
    img.save('assets/nft_shop.png', quality=95)
    print("✅ nft_shop.png")

# ==================== صورة الإحالات ====================
def generate_referrals():
    img = Image.new('RGBA', (W, H), (0,0,0,255))
    draw = ImageDraw.Draw(img)

    draw_3d_bg(draw, W, H, hex_to_rgb('#001a0d'), hex_to_rgb('#0d1a00'))
    draw_hex_grid(draw, W, H, '#00ff80', 10)

    draw_glow_circle(img, W//2, H//2, 200, hex_to_rgb('#00cc44'), 0.2)
    draw2 = ImageDraw.Draw(img)

    draw2.text((W//2, 42), "👥  نظام الإحالات", font=make_font(26), fill='#00ff88', anchor='mm')
    draw2.line([(40, 68), (W-40, 68)], fill='#00ff4440', width=1)

    # رسم شجرة إحالة
    draw_3d_card(img, draw2, W//2-40, 80, 80, 80, '#0a2a14', 220)
    draw2 = ImageDraw.Draw(img)
    draw2.text((W//2, 125), "أنت", font=make_font(16), fill='#00ff88', anchor='mm')
    draw2.ellipse([W//2-28, 88, W//2+28, 116], fill='#00994433', outline='#00ff88', width=2)

    # خطوط الشجرة
    offsets = [-280, -150, 0, 150, 280]
    for i, ox in enumerate(offsets):
        tx = W//2 + ox
        draw2.line([(W//2, 160), (tx, 210)], fill='#00ff4460', width=2)
        draw_3d_card(img, draw2, tx-35, 210, 70, 60, '#051a0a', 200)
        draw2 = ImageDraw.Draw(img)
        draw2.ellipse([tx-20, 218, tx+20, 248], fill='#00994420', outline='#00cc66', width=1)
        draw2.text((tx, 258), f"#{i+1}", font=make_font(11), fill='#00cc66', anchor='mm')

    # إحصائيات
    stats = [
        ("👥 إجمالي الإحالات", "12"),
        ("💰 أرباح الإحالات",  "1.20 جرام"),
        ("⚡ نشطون الآن",      "8"),
        ("📈 هذا الشهر",       "+3"),
    ]
    for i, (label, val) in enumerate(stats):
        sx = 40 + i * ((W-80)//4 + 5)
        draw_3d_card(img, draw2, sx, H-110, (W-80)//4-5, 80, '#081a0f', 210)
        draw2 = ImageDraw.Draw(img)
        draw2.text((sx+10, H-98), label, font=make_font(12), fill='#88cc99')
        draw2.text((sx+10, H-72), val,   font=make_font(20), fill='#00ff88')

    img = img.convert('RGB')
    img.save('assets/referrals.png', quality=95)
    print("✅ referrals.png")

# ==================== صورة المكافآت اليومية ====================
def generate_daily():
    img = Image.new('RGBA', (W, H), (0,0,0,255))
    draw = ImageDraw.Draw(img)

    draw_3d_bg(draw, W, H, hex_to_rgb('#1a0d00'), hex_to_rgb('#0d1a2a'))
    draw_hex_grid(draw, W, H, '#ff9900', 8)

    draw_glow_circle(img, W//2, 150, 150, hex_to_rgb('#ff6600'), 0.25)
    draw2 = ImageDraw.Draw(img)

    draw2.text((W//2, 42), "📅  المكافآت اليومية", font=make_font(26), fill='#ffaa00', anchor='mm')
    draw2.line([(40, 68), (W-40, 68)], fill='#ff990040', width=1)

    # شبكة الأيام
    days_show = 30
    cols = 10
    rows = math.ceil(days_show / cols)
    cw = (W - 80) // cols
    ch = (H - 130) // rows

    import random
    claimed = {1,2,3,4,5,6,7}
    today   = 8

    for d in range(1, days_show+1):
        col = (d-1) % cols
        row = (d-1) // cols
        x = 40 + col * cw
        y = 80 + row * ch

        if d in claimed:
            bg, txt = '#0a2a0a', '#00ff88'
            icon = "✓"
        elif d == today:
            bg, txt = '#2a1a00', '#FFD700'
            icon = "🎁"
        elif d < today:
            bg, txt = '#1a0a0a', '#ff4444'
            icon = "✗"
        else:
            bg, txt = '#0a0a1a', '#666688'
            icon = str(d)

        draw_3d_card(img, draw2, x+2, y+2, cw-4, ch-4, bg, 200)
        draw2 = ImageDraw.Draw(img)
        draw2.text((x+cw//2, y+ch//2-6), str(d), font=make_font(13), fill=txt, anchor='mm')
        draw2.text((x+cw//2, y+ch//2+10), icon, font=make_font(10), fill=txt, anchor='mm')

    # مكافأة اليوم
    draw_3d_card(img, draw2, 40, H-55, W-80, 38, '#1a1000', 220)
    draw2 = ImageDraw.Draw(img)
    draw2.text((W//2, H-32), "🎁  مكافأة اليوم 8:  0.20 جرام ذهب  —  اضغط للاستلام!", 
               font=make_font(15), fill='#FFD700', anchor='mm')

    img = img.convert('RGB')
    img.save('assets/daily.png', quality=95)
    print("✅ daily.png")

if __name__ == "__main__":
    print("🎨 جاري إنشاء الصور 3D...")
    generate_welcome()
    generate_mining()
    generate_balance()
    generate_nft()
    generate_referrals()
    generate_daily()
    print("\n✅ تم إنشاء جميع الصور في مجلد assets/")
