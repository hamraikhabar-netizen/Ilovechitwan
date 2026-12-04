LOGO = "assets/file_00000000b28c8208bbcc5d31991825cf.png"


def make_card(title, photo, out):
    S = 1080
    card = Image.new("RGB", (S, S), (10, 25, 90))
    d = ImageDraw.Draw(card)

    # ---------- photo / logo ----------
    PH = 700
    if photo:
        card.paste(cover(crop_logo(photo), S, PH), (0, 0))
    else:
        bg = Image.new("RGB", (S, PH), (255, 255, 255))
        try:
            logo = Image.open(LOGO).convert("RGBA")
            maxw, maxh = int(S * 0.7), int(PH * 0.6)
            s = min(maxw / logo.width, maxh / logo.height)
            logo = logo.resize((int(logo.width * s), int(logo.height * s)),
                               Image.LANCZOS)
            bg.paste(logo, ((S - logo.width) // 2, (PH - logo.height) // 2), logo)
        except Exception as ex:
            print("Logo error:", ex)
        card.paste(bg, (0, 0))

    # ---------- navy panel + red line ----------
    d.rectangle((0, PH, S, 985), fill=(10, 25, 90))
    d.line((0, PH, S, PH), fill=(210, 20, 30), width=5)

    # ---------- headline (1st line white, baki yellow) ----------
    size = 88
    while True:
        fh = font(F_HEAD, size)
        lines = wrap(d, title, fh, S - 100)
        if len(lines) <= 3 or size <= 56:
            break
        size -= 4
    lines = lines[:3]
    lh = int(size * 1.35)
    y = PH + (285 - lh * len(lines)) // 2 + 5
    for i, ln in enumerate(lines):
        x = (S - text_w(d, ln, fh)) // 2
        d.text((x + 3, y + 3), ln, font=fh, fill=(0, 0, 0))
        d.text((x, y), ln, font=fh,
               fill=(255, 255, 255) if i == 0 else (255, 214, 0))
        y += lh

    # ---------- date badge ----------
    fb = font(F_BOLD, 34)
    dtxt = nepali_date()
    bw = int(text_w(d, dtxt, fb)) + 120
    d.rounded_rectangle((22, 28, 22 + bw, 84), radius=28, fill=(200, 20, 30))
    d.rounded_rectangle((38, 40, 72, 72), radius=5, outline="white", width=3)
    d.text((92, 24), dtxt, font=fb, fill="white")

    # ---------- footer ----------
    d.rectangle((0, 985, S, S), fill=(200, 20, 30))
    f1, f2 = font(F_BOLD, 30), font(F_SEMI, 30)
    d.text((58, 1010), "पूरा समाचार कमेन्टमा", font=f1, fill="white")
    d.line((362, 1008, 362, 1058), fill="white", width=2)
    d.ellipse((412, 1005, 466, 1059), fill=(24, 119, 242))
    d.text((430, 1000), "f", font=font(F_HEAD, 52), fill="white")
    d.text((480, 1010), "ilovechitwan", font=font(F_BOLD, 32), fill="white")
    d.line((720, 1008, 720, 1058), fill="white", width=2)
    d.text((750, 1010), "सधै समाचार, सत्य समाचार", font=f2, fill="white")

    card.save(out, quality=95)
