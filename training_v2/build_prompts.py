#!/usr/bin/env python3
"""Build clean-license bilingual prompt sets for Capy Nano TTS Approach 2.

Generates:
  - ab_bench_30.jsonl: 30 prompts (10 pure Thai, 10 Thai-English code-switch
    targeting CODESWITCH.md failure words, 10 crisp pure English) for A/B
    listening & objective teacher comparison (VoxCPM2 vs MOSS-TTS v1.5).
  - starter_corpus.jsonl: ~180+ clean bilingual starter prompts (~60% Thai,
    ~25% pure English, ~15% Thai-English code-switch + NVDA short echo items).

Also supports scaling up to 8,000-15,000 prompts (~15-25 hours/voice) by
importing external Apache-2.0 / CC0 / CC-BY-4.0 text corpora:
  --makham-texts    MakHamTTS-dataset texts (CC-BY-4.0, attribution required)
  --common-voice-th Mozilla Common Voice Thai sentences (CC0)
  --libritts-r      LibriTTS-R English transcripts (CC-BY-4.0)

Usage:
  python3 training_v2/build_prompts.py --out-dir out/prompts
  python3 training_v2/build_prompts.py --out-dir out/prompts \\
    --makham-texts makham.jsonl --libritts-r libritts.txt \\
    --target-total 10000 --ratio-th 0.60 --ratio-en 0.25 --ratio-cs 0.15
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# 30-prompt A/B benchmark (10 TH + 10 CS + 10 EN)
# ---------------------------------------------------------------------------

AB_BENCH_THAI: list[tuple[str, str, list[str]]] = [
    ("คิวที่ 42 กรุณามาที่ช่อง 3 ค่ะ", "คิวที่ 42 กรุณามาที่ช่อง 3 ครับ", ["คิวที่", "42", "ช่อง 3"]),
    ("อาหารของคุณพร้อมแล้วค่ะ สามารถรับได้ที่เคาน์เตอร์ด้านหน้านะคะ", "อาหารของคุณพร้อมแล้วครับ สามารถรับได้ที่เคาน์เตอร์ด้านหน้านะครับ", ["เคาน์เตอร์"]),
    ("คุณปัณฑารีย์และคุณชญานิศมีนัดเวลาสิบโมงครึ่งค่ะ", "คุณปัณฑารีย์และคุณชญานิศมีนัดเวลาสิบโมงครึ่งครับ", ["ปัณฑารีย์", "ชญานิศ"]),
    ("เต้หล่อมาก มิ้นท์สวยมาก แล้วเจอกันที่สยามนะคะ", "เต้หล่อมาก มิ้นท์สวยมาก แล้วเจอกันที่สยามนะครับ", ["เต้", "มิ้นท์", "สยาม"]),
    ("กรุณาส่งของมาที่บ้านเลขที่ 99/12 ถนนพระราม 4 รหัสไปรษณีย์ 10330 ค่ะ", "กรุณาส่งของมาที่บ้านเลขที่ 99/12 ถนนพระราม 4 รหัสไปรษณีย์ 10330 ครับ", ["10330"]),
    ("ติดต่อฝ่ายบริการลูกค้าได้ที่เบอร์ 081 234 5678 ทุกวันค่ะ", "ติดต่อฝ่ายบริการลูกค้าได้ที่เบอร์ 081 234 5678 ทุกวันครับ", ["081"]),
    ("ยอดชำระทั้งหมด 1,250 บาท ถ้วน ขอบคุณที่ใช้บริการนะคะ", "ยอดชำระทั้งหมด 1,250 บาท ถ้วน ขอบคุณที่ใช้บริการนะครับ", ["1,250"]),
    ("อุปกรณ์พร้อมใช้งานแล้วค่ะ อุณหภูมิปัจจุบัน 25 องศาเซลเซียส", "อุปกรณ์พร้อมใช้งานแล้วครับ อุณหภูมิปัจจุบัน 25 องศาเซลเซียส", ["25", "องศาเซลเซียส"]),
    ("วันนี้ลมเย็นสบาย ฟ้าครึ้มนิดหน่อย อย่าลืมพกร่มก่อนออกจากบ้านนะคะ", "วันนี้ลมเย็นสบาย ฟ้าครึ้มนิดหน่อย อย่าลืมพกร่มก่อนออกจากบ้านนะครับ", ["พกร่ม"]),
    ("ประกาศแจ้งเลื่อนกำหนดการประชุมประจำเดือนเป็นวันศุกร์ที่ 28 นี้ค่ะ", "ประกาศแจ้งเลื่อนกำหนดการประชุมประจำเดือนเป็นวันศุกร์ที่ 28 นี้ครับ", ["กำหนดการประชุม"]),
]

# Directly targets failure/hard words documented in CODESWITCH.md.
AB_BENCH_CODESWITCH: list[tuple[str, str, list[str]]] = [
    ("กรุณาเปลี่ยน password ของคุณเพื่อความปลอดภัยก่อนใช้งานนะคะ", "กรุณาเปลี่ยน password ของคุณเพื่อความปลอดภัยก่อนใช้งานนะครับ", ["password"]),
    ("ระบบ AI marketing ของเราช่วยวิเคราะห์ยอดขายได้แบบเรียลไทม์ค่ะ", "ระบบ AI marketing ของเราช่วยวิเคราะห์ยอดขายได้แบบเรียลไทม์ครับ", ["AI", "marketing"]),
    ("เราส่ง email ยืนยันพร้อมไฟล์ receipt และใบกำกับ VAT ให้แล้วนะคะ", "เราส่ง email ยืนยันพร้อมไฟล์ receipt และใบกำกับ VAT ให้แล้วนะครับ", ["email", "receipt", "VAT"]),
    ("รับสิทธิ์ discount พิเศษ 20 เปอร์เซ็นต์ พร้อม warranty หนึ่งปีเต็มค่ะ", "รับสิทธิ์ discount พิเศษ 20 เปอร์เซ็นต์ พร้อม warranty หนึ่งปีเต็มครับ", ["discount", "warranty"]),
    ("เที่ยวบินจาก Bangkok ไป Chiang Mai พร้อมให้ check-in ที่เคาน์เตอร์แล้วค่ะ", "เที่ยวบินจาก Bangkok ไป Chiang Mai พร้อมให้ check-in ที่เคาน์เตอร์แล้วครับ", ["Bangkok", "Chiang Mai", "check-in"]),
    ("ลูกค้าสามารถสแกน QR code เพื่อชำระเงินผ่าน mobile app ได้เลยนะคะ", "ลูกค้าสามารถสแกน QR code เพื่อชำระเงินผ่าน mobile app ได้เลยนะครับ", ["QR code", "mobile app"]),
    ("โปรโมชั่นนี้รองรับทั้ง iPhone และ Android พร้อมบริการ free delivery ค่ะ", "โปรโมชั่นนี้รองรับทั้ง iPhone และ Android พร้อมบริการ free delivery ครับ", ["iPhone", "Android", "free delivery"]),
    ("กรุณาดาวน์โหลดไฟล์ PDF และ Excel จากลิงก์ใน LINE official ของเรานะคะ", "กรุณาดาวน์โหลดไฟล์ PDF และ Excel จากลิงก์ใน LINE official ของเรานะครับ", ["PDF", "Excel", "LINE"]),
    ("ช่วงเช้ามี workout เบาเบา แล้วค่อยทำงานต่อบน Canva นะคะ", "ช่วงเช้ามี workout เบาเบา แล้วค่อยทำงานต่อบน Canva นะครับ", ["workout", "Canva"]),
    ("คืนนี้ดู Netflix กับ YouTube เสร็จแล้วอย่าลืมอัปเดตคอร์ส Machine Learning ค่ะ", "คืนนี้ดู Netflix กับ YouTube เสร็จแล้วอย่าลืมอัปเดตคอร์ส Machine Learning ครับ", ["Netflix", "YouTube", "Machine Learning"]),
]

AB_BENCH_ENGLISH: list[str] = [
    "Good morning! Your order number forty-two is ready at counter three.",
    "Please reset your password and verify your email address before logging in.",
    "We offer a twenty percent discount with a full one-year warranty.",
    "Thank you for contacting customer service. Our team will reply shortly.",
    "Scan the QR code to complete your payment and download the PDF receipt.",
    "Your flight from Bangkok to Chiang Mai is now open for check-in.",
    "Our new AI marketing dashboard exports weekly reports directly to Excel.",
    "Update the mobile application on your iPhone to access the latest features.",
    "Clear pronunciation matters for names, numbers, acronyms, and everyday speech.",
    "Machine Learning models run smoothly when trained on clean bilingual audio.",
]

# ---------------------------------------------------------------------------
# Starter corpus (~180+ items: TH + EN + CS + short NVDA character echo)
# ---------------------------------------------------------------------------

STARTER_THAI_TEMPLATES: list[tuple[str, str]] = [
    ("สวัสดีค่ะ ยินดีต้อนรับสู่ร้านของเราค่ะ", "สวัสดีครับ ยินดีต้อนรับสู่ร้านของเราครับ"),
    ("ได้รับข้อความแล้วค่ะ เดี๋ยวทีมงานจะติดต่อกลับภายในห้านาทีนะคะ", "ได้รับข้อความแล้วครับ เดี๋ยวทีมงานจะติดต่อกลับภายในห้านาทีนะครับ"),
    ("สินค้ารุ่นนี้เหลือชิ้นสุดท้ายแล้วนะคะ สนใจกดสั่งซื้อได้เลยค่ะ", "สินค้ารุ่นนี้เหลือชิ้นสุดท้ายแล้วครับ สนใจกดสั่งซื้อได้เลยครับ"),
    ("พรุ่งนี้คุณมีนัดกับคุณหมอเวลาสิบโมงเช้านะคะ", "พรุ่งนี้คุณมีนัดกับคุณหมอเวลาสิบโมงเช้านะครับ"),
    ("วันนี้มีโปรโมชั่นพิเศษสำหรับลูกค้าทุกคนนะคะ", "วันนี้มีโปรโมชั่นพิเศษสำหรับลูกค้าทุกคนนะครับ"),
    ("สวัสดีค่ะ วันนี้เรามีกาแฟเย็นและขนมอบสดใหม่นะคะ", "สวัสดีครับ วันนี้เรามีกาแฟเย็นและขนมอบสดใหม่นะครับ"),
    ("รถของคุณซ่อมเสร็จแล้วค่ะ กรุณารับรถได้เลยนะคะ", "รถของคุณซ่อมเสร็จแล้วครับ กรุณารับรถได้เลยนะครับ"),
    ("กรุณารอสักครู่ค่ะ เจ้าหน้าที่กำลังตรวจสอบข้อมูลให้คุณอยู่ค่ะ", "กรุณารอสักครู่ครับ เจ้าหน้าที่กำลังตรวจสอบข้อมูลให้คุณอยู่ครับ"),
    ("ขอบคุณที่ไว้วางใจเลือกใช้บริการกับเรามาโดยตลอดนะคะ", "ขอบคุณที่ไว้วางใจเลือกใช้บริการกับเรามาโดยตลอดนะครับ"),
    ("ยอดสั่งซื้อของคุณได้รับการยืนยันเรียบร้อยแล้วค่ะ", "ยอดสั่งซื้อของคุณได้รับการยืนยันเรียบร้อยแล้วครับ"),
    ("พัสดุกำลังจัดส่งและจะถึงมือคุณภายในสองวันทำการนะคะ", "พัสดุกำลังจัดส่งและจะถึงมือคุณภายในสองวันทำการนะครับ"),
    ("กรุณาตรวจสอบชื่อและเบอร์โทรศัพท์ให้ถูกต้องก่อนยืนยันค่ะ", "กรุณาตรวจสอบชื่อและเบอร์โทรศัพท์ให้ถูกต้องก่อนยืนยันครับ"),
    ("ร้านเปิดให้บริการทุกวันตั้งแต่แปดโมงเช้าถึงสองทุ่มนะคะ", "ร้านเปิดให้บริการทุกวันตั้งแต่แปดโมงเช้าถึงสองทุ่มนะครับ"),
    ("หากต้องการใบเสร็จรับเงินฉบับเต็ม สามารถแจ้งพนักงานได้เลยค่ะ", "หากต้องการใบเสร็จรับเงินฉบับเต็ม สามารถแจ้งพนักงานได้เลยครับ"),
    ("ขณะนี้มีคิวรอทั้งหมดเจ็ดคิว คาดว่าจะใช้เวลาประมาณสิบห้านาทีค่ะ", "ขณะนี้มีคิวรอทั้งหมดเจ็ดคิว คาดว่าจะใช้เวลาประมาณสิบห้านาทีครับ"),
    ("คุณพีร์พัฒน์กรุณามารับเอกสารที่โต๊ะทะเบียนชั้นสองค่ะ", "คุณพีร์พัฒน์กรุณามารับเอกสารที่โต๊ะทะเบียนชั้นสองครับ"),
    ("คุณโจกับคุณต้นกำลังเดินทางมาถึงในอีกสิบนาทีนะคะ", "คุณโจกับคุณต้นกำลังเดินทางมาถึงในอีกสิบนาทีนะครับ"),
    ("ขออภัยในความไม่สะดวกค่ะ ระบบกำลังอยู่ระหว่างการปรับปรุง", "ขออภัยในความไม่สะดวกครับ ระบบกำลังอยู่ระหว่างการปรับปรุง"),
    ("กดหมายเลขหนึ่งเพื่อติดต่อฝ่ายขาย หรือหมายเลขสองเพื่อแจ้งปัญหาค่ะ", "กดหมายเลขหนึ่งเพื่อติดต่อฝ่ายขาย หรือหมายเลขสองเพื่อแจ้งปัญหาครับ"),
    ("ราคาพิเศษวันนี้เพียง 399 บาท จากราคาปกติ 590 บาทค่ะ", "ราคาพิเศษวันนี้เพียง 399 บาท จากราคาปกติ 590 บาทครับ"),
    ("ส่งสินค้าไปที่ตำบลสุเทพ อำเภอเมือง จังหวัดเชียงใหม่ 50200 ค่ะ", "ส่งสินค้าไปที่ตำบลสุเทพ อำเภอเมือง จังหวัดเชียงใหม่ 50200 ครับ"),
    ("ที่อยู่จัดส่ง เขตปทุมวัน กรุงเทพมหานคร รหัสไปรษณีย์ 10330 ค่ะ", "ที่อยู่จัดส่ง เขตปทุมวัน กรุงเทพมหานคร รหัสไปรษณีย์ 10330 ครับ"),
    ("หมายเลขโทรศัพท์สำนักงาน 02 123 4567 ต่อ 108 ค่ะ", "หมายเลขโทรศัพท์สำนักงาน 02 123 4567 ต่อ 108 ครับ"),
    ("การชำระเงินผ่านพร้อมเพย์สำเร็จแล้ว ขอบคุณมากนะคะ", "การชำระเงินผ่านพร้อมเพย์สำเร็จแล้ว ขอบคุณมากนะครับ"),
    ("วันเสาร์และอาทิตย์มีกิจกรรมเวิร์กชอปพิเศษสำหรับผู้เริ่มต้นค่ะ", "วันเสาร์และอาทิตย์มีกิจกรรมเวิร์กชอปพิเศษสำหรับผู้เริ่มต้นครับ"),
    ("กรุณารักษาระยะห่างและดูแลสุขภาพด้วยนะคะ", "กรุณารักษาระยะห่างและดูแลสุขภาพด้วยนะครับ"),
    ("เสียงนี้ถูกสร้างขึ้นเพื่อทดสอบความคมชัดของพยัญชนะและวรรณยุกต์ไทยค่ะ", "เสียงนี้ถูกสร้างขึ้นเพื่อทดสอบความคมชัดของพยัญชนะและวรรณยุกต์ไทยครับ"),
    ("น้ำทะเลใสสะอาดมาก เหมาะแก่การพักผ่อนกับครอบครัวในวันหยุดค่ะ", "น้ำทะเลใสสะอาดมาก เหมาะแก่การพักผ่อนกับครอบครัวในวันหยุดครับ"),
    ("ปลาว่ายน้ำวนไปวนมาอยู่ในบ่อกว้างหน้าบ้านอย่างมีความสุขค่ะ", "ปลาว่ายน้ำวนไปวนมาอยู่ในบ่อกว้างหน้าบ้านอย่างมีความสุขครับ"),
    ("ขวดน้ำแก้ววางอยู่บนโต๊ะไม้สีอ่อนริมหน้าต่างค่ะ", "ขวดน้ำแก้ววางอยู่บนโต๊ะไม้สีอ่อนริมหน้าต่างครับ"),
    ("ดอกไม้บานสะพรั่งเต็มสวนในช่วงต้นฤดูหนาวของภาคเหนือค่ะ", "ดอกไม้บานสะพรั่งเต็มสวนในช่วงต้นฤดูหนาวของภาคเหนือครับ"),
    ("โปรดตรวจสอบสัมภาระของคุณก่อนลงจากรถโดยสารทุกครั้งนะคะ", "โปรดตรวจสอบสัมภาระของคุณก่อนลงจากรถโดยสารทุกครั้งนะครับ"),
    ("ค่าบริการรายเดือนจะถูกตัดอัตโนมัติในวันที่หนึ่งของทุกเดือนค่ะ", "ค่าบริการรายเดือนจะถูกตัดอัตโนมัติในวันที่หนึ่งของทุกเดือนครับ"),
    ("ระบบบันทึกข้อมูลการจองห้องประชุมเรียบร้อยแล้วค่ะ", "ระบบบันทึกข้อมูลการจองห้องประชุมเรียบร้อยแล้วครับ"),
    ("อาหารจานนี้รสชาติกลมกล่อม เผ็ดกำลังดี ทานคู่กับข้าวสวยร้อนร้อนค่ะ", "อาหารจานนี้รสชาติกลมกล่อม เผ็ดกำลังดี ทานคู่กับข้าวสวยร้อนร้อนครับ"),
    ("คำแนะนำเพิ่มเติม สามารถดูรายละเอียดได้ในคู่มือการใช้งานนะคะ", "คำแนะนำเพิ่มเติม สามารถดูรายละเอียดได้ในคู่มือการใช้งานนะครับ"),
]

# Parameterized SME number/queue/price Thai rows for clean diversity (~70 rows total with above)
def _generated_thai_rows() -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = list(STARTER_THAI_TEMPLATES)
    queues = [(12, 1), (18, 2), (25, 4), (37, 5), (56, 2), (73, 3), (89, 1), (104, 6)]
    for q, c in queues:
        rows.append((f"คิวที่ {q} กรุณาติดต่อช่องบริการที่ {c} ค่ะ", f"คิวที่ {q} กรุณาติดต่อช่องบริการที่ {c} ครับ"))
    prices = [149, 250, 499, 780, 1290, 2450, 3990, 8500]
    for p in prices:
        rows.append((f"ยอดรวมสุทธิ {p:,} บาท กรุณาชำระภายในวันนี้ค่ะ", f"ยอดรวมสุทธิ {p:,} บาท กรุณาชำระภายในวันนี้ครับ"))
    times = ["08:30", "09:15", "11:00", "13:45", "15:20", "17:00", "19:30"]
    for t in times:
        rows.append((f"นัดหมายของคุณยืนยันแล้วในเวลา {t} น. ค่ะ", f"นัดหมายของคุณยืนยันแล้วในเวลา {t} น. ครับ"))
    phones = ["089 456 7812", "092 314 5566", "064 908 1122", "082 777 3456"]
    for ph in phones:
        rows.append((f"หากมีข้อสงสัยโทรสอบถามได้ที่ {ph} นะคะ", f"หากมีข้อสงสัยโทรสอบถามได้ที่ {ph} นะครับ"))
    postcodes = [("บางรัก", "10500"), ("จตุจักร", "10900"), ("เมืองขอนแก่น", "40000"), ("หาดใหญ่", "90110")]
    for dist, pc in postcodes:
        rows.append((f"ปลายทางจัดส่งเขต{dist} รหัสไปรษณีย์ {pc} ค่ะ", f"ปลายทางจัดส่งเขต{dist} รหัสไปรษณีย์ {pc} ครับ"))
    days = ["วันจันทร์", "วันอังคาร", "วันพุธ", "วันพฤหัสบดี", "วันศุกร์"]
    for d in days:
        rows.append((f"พัสดุรอบถัดไปจะจัดส่งใน{d}ช่วงเช้าค่ะ", f"พัสดุรอบถัดไปจะจัดส่งใน{d}ช่วงเช้าครับ"))
    return rows

STARTER_CODESWITCH: list[tuple[str, str, list[str]]] = [
    ("อย่าลืมกด Like และแชร์ให้เพื่อนเพื่อนด้วยนะคะ", "อย่าลืมกด Like และแชร์ให้เพื่อนเพื่อนด้วยนะครับ", ["Like"]),
    ("ลูกค้าสามารถ login เข้าใช้งานบัญชีได้ทันทีค่ะ", "ลูกค้าสามารถ login เข้าใช้งานบัญชีได้ทันทีครับ", ["login"]),
    ("ระบบกำลัง update application เวอร์ชั่นล่าสุดอยู่ค่ะ", "ระบบกำลัง update application เวอร์ชั่นล่าสุดอยู่ครับ", ["update", "application"]),
    ("กรุณากรอกข้อมูล booking และเลือกเวลาที่สะดวกนะคะ", "กรุณากรอกข้อมูล booking และเลือกเวลาที่สะดวกนะครับ", ["booking"]),
    ("สินค้านี้มีบริการ free delivery ทั่วประเทศค่ะ", "สินค้านี้มีบริการ free delivery ทั่วประเทศครับ", ["free delivery"]),
    ("สามารถติดต่อ customer service ได้ตลอดยี่สิบสี่ชั่วโมงนะคะ", "สามารถติดต่อ customer service ได้ตลอดยี่สิบสี่ชั่วโมงนะครับ", ["customer service"]),
    ("กรุณาส่งไฟล์ presentation เป็น PDF ก่อนเที่ยงค่ะ", "กรุณาส่งไฟล์ presentation เป็น PDF ก่อนเที่ยงครับ", ["presentation", "PDF"]),
    ("ทีมงานอัปเดตตารางงานใน Excel และ Google Sheet แล้วนะคะ", "ทีมงานอัปเดตตารางงานใน Excel และ Google Sheet แล้วนะครับ", ["Excel", "Google Sheet"]),
    ("ระบบรองรับการจ่ายผ่าน credit card และ QR code ค่ะ", "ระบบรองรับการจ่ายผ่าน credit card และ QR code ครับ", ["credit card", "QR code"]),
    ("แจ้งปัญหาการใช้งานได้ที่ email support ของบริษัทนะคะ", "แจ้งปัญหาการใช้งานได้ที่ email support ของบริษัทนะครับ", ["email", "support"]),
    ("โปรโมชั่นพิเศษรับ discount สูงสุดสามสิบเปอร์เซ็นต์ค่ะ", "โปรโมชั่นพิเศษรับ discount สูงสุดสามสิบเปอร์เซ็นต์ครับ", ["discount"]),
    ("เรามีรับประกัน warranty สินค้าทุกชิ้นนานสองปีเต็มค่ะ", "เรามีรับประกัน warranty สินค้าทุกชิ้นนานสองปีเต็มครับ", ["warranty"]),
    ("ออกใบเสร็จ receipt และใบกำกับภาษี VAT อัตโนมัติค่ะ", "ออกใบเสร็จ receipt และใบกำกับภาษี VAT อัตโนมัติครับ", ["receipt", "VAT"]),
    ("กรุณาเช็กสถานะ flight และ gate ก่อนเข้า check-in ค่ะ", "กรุณาเช็กสถานะ flight และ gate ก่อนเข้า check-in ครับ", ["flight", "gate", "check-in"]),
    ("สาขาหลักตั้งอยู่ที่ Bangkok และสาขาใหม่ที่ Chiang Mai ค่ะ", "สาขาหลักตั้งอยู่ที่ Bangkok และสาขาใหม่ที่ Chiang Mai ครับ", ["Bangkok", "Chiang Mai"]),
    ("คอร์สออนไลน์เรื่อง AI และ Machine Learning เปิดรับสมัครแล้วนะคะ", "คอร์สออนไลน์เรื่อง AI และ Machine Learning เปิดรับสมัครแล้วนะครับ", ["AI", "Machine Learning"]),
    ("ฝ่าย marketing กำลังเตรียมแคมเปญใหม่สำหรับไตรมาสหน้าค่ะ", "ฝ่าย marketing กำลังเตรียมแคมเปญใหม่สำหรับไตรมาสหน้าครับ", ["marketing"]),
    ("ดาวน์โหลดเอกสารสรุปการประชุมได้ที่หน้า dashboard นะคะ", "ดาวน์โหลดเอกสารสรุปการประชุมได้ที่หน้า dashboard นะครับ", ["dashboard"]),
    ("กรุณาตั้งค่า password ใหม่อย่างน้อยแปดตัวอักษรค่ะ", "กรุณาตั้งค่า password ใหม่อย่างน้อยแปดตัวอักษรครับ", ["password"]),
    ("ลูกค้าสามารถดู breakfast menu ได้จากหน้า kiosk ค่ะ", "ลูกค้าสามารถดู breakfast menu ได้จากหน้า kiosk ครับ", ["breakfast menu", "kiosk"]),
    ("อย่าลืมสำรองข้อมูลบน cloud storage ทุกสัปดาห์นะคะ", "อย่าลืมสำรองข้อมูลบน cloud storage ทุกสัปดาห์นะครับ", ["cloud storage"]),
    ("ระบบจะส่ง notification แจ้งเตือนทาง LINE ทันทีค่ะ", "ระบบจะส่ง notification แจ้งเตือนทาง LINE ทันทีครับ", ["notification", "LINE"]),
    ("งานออกแบบโปสเตอร์ชุดนี้ทำด้วย Canva และ Photoshop ค่ะ", "งานออกแบบโปสเตอร์ชุดนี้ทำด้วย Canva และ Photoshop ครับ", ["Canva", "Photoshop"]),
    ("อัปเดตซอฟต์แวร์ Microsoft บนเครื่องคอมพิวเตอร์ให้เรียบร้อยนะคะ", "อัปเดตซอฟต์แวร์ Microsoft บนเครื่องคอมพิวเตอร์ให้เรียบร้อยนะครับ", ["Microsoft"]),
    ("หลังจบ session workout ควรดื่มน้ำสะอาดเยอะเยอะค่ะ", "หลังจบ session workout ควรดื่มน้ำสะอาดเยอะเยอะครับ", ["session", "workout"]),
    ("คืนวันหยุดพักผ่อนด้วยการดู Netflix และฟัง podcast นะคะ", "คืนวันหยุดพักผ่อนด้วยการดู Netflix และฟัง podcast นะครับ", ["Netflix", "podcast"]),
    ("วิดีโอสาธิตการใช้งานอยู่บน YouTube channel ของเราค่ะ", "วิดีโอสาธิตการใช้งานอยู่บน YouTube channel ของเราครับ", ["YouTube"]),
    ("ใช้ iPhone หรือ iPad ถ่ายภาพสลิปโอนเงินได้เลยค่ะ", "ใช้ iPhone หรือ iPad ถ่ายภาพสลิปโอนเงินได้เลยครับ", ["iPhone", "iPad"]),
    ("ตรวจสอบ promotion ล่าสุดและส่วนลดพิเศษหน้าเว็บไซต์ค่ะ", "ตรวจสอบ promotion ล่าสุดและส่วนลดพิเศษหน้าเว็บไซต์ครับ", ["promotion"]),
    ("สมัครสมาชิกวันนี้รับสิทธิ์ free trial เจ็ดวันเต็มนะคะ", "สมัครสมาชิกวันนี้รับสิทธิ์ free trial เจ็ดวันเต็มนะครับ", ["free trial"]),
]

STARTER_ENGLISH: list[str] = [
    "Welcome to our store. How may I help you today?",
    "Your appointment is confirmed for tomorrow morning at ten o'clock.",
    "Please check your email inbox for the confirmation link and receipt.",
    "We have received your message and our team will reply within five minutes.",
    "This item is currently low in stock. Place your order before it sells out.",
    "Your vehicle service is complete and ready for pickup at the front desk.",
    "System ready. Current room temperature is twenty-five degrees Celsius.",
    "Press one for sales inquiries, or press two for technical support.",
    "Free delivery is available nationwide for orders above one thousand baht.",
    "Your payment has been processed successfully. Thank you for shopping with us.",
    "Please update your password regularly to keep your account secure.",
    "Artificial intelligence helps small businesses analyze sales faster.",
    "Export the monthly summary as a PDF file or an Excel spreadsheet.",
    "Enjoy fresh iced coffee and warm bakery items served all day long.",
    "Follow our channel for weekly tutorials on design, marketing, and software.",
    "Check-in opens two hours prior to departure at the Bangkok terminal.",
    "Our Chiang Mai branch opens daily from eight in the morning until eight at night.",
    "Please verify your shipping address and postal code before checking out.",
    "High-clarity speech synthesis requires clean, balanced training recordings.",
    "Scan the QR code displayed on the screen to connect your mobile app.",
    "Thank you for your patience while we verify your warranty registration.",
    "The discount code applies automatically to eligible items in your cart.",
    "Value added tax is included in the final total shown on your invoice.",
    "Backup all important project documents to secure cloud storage every Friday.",
    "Watch the quick onboarding video on YouTube to get started right away.",
    "Short phrases, clear vowels, and crisp consonants improve intelligibility.",
    "Fresh rain cooled the evening breeze across the quiet city streets.",
    "Double-check the serial number printed on the back of your device.",
    "Morning workouts improve focus and energy throughout the workday.",
    "We appreciate your feedback and continue improving every release.",
    "Contact support with your order ID for fast replacement assistance.",
    "Automatic billing takes place on the first business day of each month.",
    "A smooth bilingual voice handles Thai and English seamlessly together.",
    "Open the settings menu, select audio output, and test the speaker volume.",
    "Keep the microphone steady and record in a quiet room without echo.",
    "The quick brown fox jumps over the lazy dog near the riverbank.",
    "Clear sibilants like s, sh, and ch make synthetic speech sound sharper.",
    "Please arrive ten minutes early for your scheduled clinic consultation.",
    "Your package is out for delivery and should arrive this afternoon.",
    "Customer satisfaction remains our highest priority every single day.",
]

# Short NVDA character-echo subset (keeps screen-reader capability intact)
STARTER_SHORT: list[str] = [
    "ก", "ข", "ค", "ง", "จ", "ช", "ซ", "ด", "ต", "น", "บ", "ป", "ม", "ย", "ร", "ล", "ว", "ส", "ห", "อ",
    "๐", "๑", "๒", "๓", "๔", "๕", "๖", "๗", "๘", "๙",
    "A", "B", "C", "D", "E", "S", "T", "X", "Y", "Z",
    "ครับ", "ค่ะ", "ใช่", "ไม่", "โอเค",
]

# Normalized key for deduplication
def _norm_key(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip().lower())


def _stable_id(prefix: str, idx: int, text: str) -> str:
    h = hashlib.sha1(text.encode("utf-8")).hexdigest()[:6]
    return f"{prefix}_{idx:05d}_{h}"


def _read_external_texts(path: Path) -> list[str]:
    texts: list[str] = []
    if path.suffix.lower() == ".jsonl":
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            val = obj.get("text") or obj.get("sentence") or obj.get("prompt") or ""
            if val:
                texts.append(str(val).strip())
    elif path.suffix.lower() == ".csv":
        import csv
        with path.open("r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            col = None
            if reader.fieldnames:
                for cand in ("text", "sentence", "prompt", "transcript"):
                    if cand in reader.fieldnames:
                        col = cand
                        break
            if col:
                for row in reader:
                    val = (row.get(col) or "").strip()
                    if val:
                        texts.append(val)
    else:
        for line in path.read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if s:
                texts.append(s)
    return texts


def _extract_hard_tokens(text: str) -> list[str]:
    tokens = re.findall(r"[A-Za-z][A-Za-z0-9'\-]{1,}|\d{3,}", text)
    seen: set[str] = set()
    out: list[str] = []
    for t in tokens:
        k = t.lower()
        if k not in seen:
            seen.add(k)
            out.append(t)
    return out[:12]


def _classify_lang(text: str) -> str:
    has_th = bool(re.search(r"[\u0E00-\u0E7F]", text))
    has_en = bool(re.search(r"[A-Za-z]{2,}", text))
    if has_th and has_en:
        return "cs"
    if has_en and not has_th:
        return "en"
    return "th"


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build A/B benchmark + bilingual starter/scaled prompt JSONLs")
    ap.add_argument("--out-dir", required=True, help="Output directory for JSONL prompt files")
    ap.add_argument("--makham-texts", type=Path, default=None, help="Optional MakHamTTS-dataset texts (CC-BY-4.0)")
    ap.add_argument("--common-voice-th", type=Path, default=None, help="Optional Common Voice Thai texts (CC0)")
    ap.add_argument("--libritts-r", type=Path, default=None, help="Optional LibriTTS-R English texts (CC-BY-4.0)")
    ap.add_argument("--target-total", type=int, default=0, help="Target total rows when scaling with external corpora")
    ap.add_argument("--ratio-th", type=float, default=0.60)
    ap.add_argument("--ratio-en", type=float, default=0.25)
    ap.add_argument("--ratio-cs", type=float, default=0.15)
    ap.add_argument("--min-chars", type=int, default=8)
    ap.add_argument("--max-chars", type=int, default=140)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args(argv)

    rng = random.Random(args.seed)
    out_dir = Path(args.out_dir)

    # 1. Build 30-prompt A/B benchmark
    ab_rows: list[dict[str, Any]] = []
    for i, (tf, tm, hard) in enumerate(AB_BENCH_THAI):
        ab_rows.append({
            "id": _stable_id("ab_th", i, tf),
            "text": tf, "text_f": tf, "text_m": tm,
            "lang_type": "th", "hard_tokens": hard, "source": "ab_bench",
        })
    for i, (tf, tm, hard) in enumerate(AB_BENCH_CODESWITCH):
        ab_rows.append({
            "id": _stable_id("ab_cs", i, tf),
            "text": tf, "text_f": tf, "text_m": tm,
            "lang_type": "cs", "hard_tokens": hard, "source": "ab_bench",
        })
    for i, en in enumerate(AB_BENCH_ENGLISH):
        ab_rows.append({
            "id": _stable_id("ab_en", i, en),
            "text": en, "text_f": en, "text_m": en,
            "lang_type": "en", "hard_tokens": _extract_hard_tokens(en), "source": "ab_bench",
        })

    # 2. Build starter corpus (deduplicated against itself, keeping ~60/25/15 + short echo)
    starter_rows: list[dict[str, Any]] = []
    seen: set[str] = set()

    def add_row(prefix: str, tf: str, tm: str, lang_type: str, hard: list[str], source: str) -> bool:
        k = _norm_key(tf)
        if not k or k in seen:
            return False
        seen.add(k)
        starter_rows.append({
            "id": _stable_id(prefix, len(starter_rows), tf),
            "text": tf,
            "text_f": tf,
            "text_m": tm,
            "lang_type": lang_type,
            "hard_tokens": hard,
            "source": source,
        })
        return True

    for tf, tm in _generated_thai_rows():
        add_row("th", tf, tm, "th", _extract_hard_tokens(tf), "builtin_sme_th")
    for en in STARTER_ENGLISH:
        add_row("en", en, en, "en", _extract_hard_tokens(en), "builtin_en")
    for tf, tm, hard in STARTER_CODESWITCH:
        add_row("cs", tf, tm, "cs", hard, "builtin_cs")
    for ch in STARTER_SHORT:
        add_row("short", ch, ch, "short", [], "builtin_nvda_short")

    # 3. Optional scale-up with external clean-license corpora
    ext_pools: dict[str, list[tuple[str, str]]] = {"th": [], "en": [], "cs": []}
    for src_name, src_path in [
        ("makham_cc_by_4", args.makham_texts),
        ("common_voice_th_cc0", args.common_voice_th),
        ("libritts_r_cc_by_4", args.libritts_r),
    ]:
        if src_path is None:
            continue
        if not src_path.exists():
            raise SystemExit(f"External corpus file not found: {src_path}")
        for line in _read_external_texts(src_path):
            if not (args.min_chars <= len(line) <= args.max_chars):
                continue
            k = _norm_key(line)
            if k in seen:
                continue
            lt = _classify_lang(line)
            ext_pools[lt].append((line, src_name))

    if args.target_total > 0 and any(ext_pools.values()):
        ratio_sum = max(args.ratio_th + args.ratio_en + args.ratio_cs, 1e-9)
        targets = {
            "th": int(round(args.target_total * args.ratio_th / ratio_sum)),
            "en": int(round(args.target_total * args.ratio_en / ratio_sum)),
            "cs": int(round(args.target_total * args.ratio_cs / ratio_sum)),
        }
        cur_counts = {k: sum(1 for r in starter_rows if r["lang_type"] == k) for k in ("th", "en", "cs")}
        for lt in ("th", "en", "cs"):
            pool = ext_pools[lt]
            rng.shuffle(pool)
            need = max(0, targets[lt] - cur_counts[lt])
            for text, src_name in pool[:need]:
                add_row(lt, text, text, lt, _extract_hard_tokens(text), src_name)
    else:
        for lt in ("th", "en", "cs"):
            for text, src_name in ext_pools[lt]:
                add_row(lt, text, text, lt, _extract_hard_tokens(text), src_name)

    ab_path = out_dir / "ab_bench_30.jsonl"
    starter_path = out_dir / "starter_corpus.jsonl"
    _write_jsonl(ab_path, ab_rows)
    _write_jsonl(starter_path, starter_rows)

    counts = {}
    for r in starter_rows:
        counts[r["lang_type"]] = counts.get(r["lang_type"], 0) + 1
    summary = {
        "ab_bench_path": str(ab_path),
        "ab_bench_count": len(ab_rows),
        "starter_corpus_path": str(starter_path),
        "starter_corpus_count": len(starter_rows),
        "starter_breakdown": counts,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
