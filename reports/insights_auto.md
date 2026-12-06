# Taxi Gap Finder | ข้อค้นพบ (notebook สร้างอัตโนมัติ)

- **Supply.** ตรวจพบแท็กซี่ 8,833 ครั้งใน 44,423 ภาพ (0.199 คัน/ภาพ) และหลัง smoothing ค่า taxi_rate เปลี่ยนจากค่าดิบเป็นมัธยฐาน 0.003 คัน/ภาพ. morning 96/100 กล้องผ่านเกณฑ์, afternoon 96/100 กล้องผ่านเกณฑ์. กทม. ควรตรวจซ้ำกล้องที่ตกเกณฑ์ก่อนใช้วางแผนจุดรับผู้โดยสาร

- **Demand.** morning กล้อง 603 (Silom-Naradhiwas Intersection) มี demand 2.74 และคนเดินถนน 3.87 คน/ภาพ และ afternoon กล้อง 603 (Silom-Naradhiwas Intersection) มี demand 2.93 และคนเดินถนน 3.65 คน/ภาพ. กทม. ใช้เป็นจุดเริ่มสำรวจคนรอรถจริง แยกจากคนที่เดินผ่าน

- **Gap.** morning กล้อง 603 (Silom-Naradhiwas Intersection) มี gap 3.80 และ taxi_rate 0.123 คัน/ภาพ ส่วน afternoon กล้อง 603 (Silom-Naradhiwas Intersection) มี gap 4.00 และ taxi_rate 0.161 คัน/ภาพ. คนขับอาจทดลองผ่านจุดอันดับต้นในช่วงที่ระบุเมื่อรถว่าง และเก็บข้อมูลการรับผู้โดยสารเพิ่ม

- **ความไวของอันดับ.** จาก 10 การเปรียบเทียบข้าม 2 ช่วงเวลา Spearman 0.94 ถึง 0.99 และ Jaccard Top 10 0.54 ถึง 1.00. กทม. ใช้ตำแหน่งที่ติด Top 10 หลายแบบเป็นตัวเลือกสำรวจภาคสนาม

- **Robustness.** yellow-green only (morning) Spearman 0.97, Top 10 ซ้ำ 10/10; yellow-green only (afternoon) Spearman 0.97, Top 10 ซ้ำ 10/10; taxi share (morning) Spearman 0.66, Top 10 ซ้ำ 5/10; taxi share (afternoon) Spearman 0.73, Top 10 ซ้ำ 8/10; POI-only demand (morning) Spearman 0.85, Top 10 ซ้ำ 5/10; POI-only demand (afternoon) Spearman 0.85, Top 10 ซ้ำ 3/10. อันดับเปลี่ยนพอสมควรเมื่อวัดแท็กซี่แบบอื่น ควรรายงานคู่กันและใช้จุดที่ติดทั้งสองแบบ

- **จุดที่ติดอันดับแทบทุกวิธีวัด (น่าเชื่อที่สุด).** morning: 500 (Pra Tu Num Intersection, 4/4), 603 (Silom-Naradhiwas Intersection, 4/4), 576 (Bang Lamphu Intersection, 3/4), 228 (In front of Klang Hospital on Luang Road, 3/4), 68 (In front of bangkokbank Worachak Branch on Worachak Road, 3/4), 70 (Near Thanachart Bank Public Company Limited,Branch Bang Khunphrom on Sam Sen Road, 3/4), 211 (Footbridge near Soi Ratchadaphisek 3 on Ratchadaphisek Road, 3/4), 118 (Ratchada-Sutthisan Intersection, 3/4); afternoon: 228 (In front of Klang Hospital on Luang Road, 4/4), 603 (Silom-Naradhiwas Intersection, 4/4), 68 (In front of bangkokbank Worachak Branch on Worachak Road, 3/4), 70 (Near Thanachart Bank Public Company Limited,Branch Bang Khunphrom on Sam Sen Road, 3/4), 301 (Aoo Tong Nok Intersection, 3/4), 1362 (Nakhon Chai Si Intersection, 3/4), 211 (Footbridge near Soi Ratchadaphisek 3 on Ratchadaphisek Road, 3/4), 500 (Pra Tu Num Intersection, 3/4), 118 (Ratchada-Sutthisan Intersection, 3/4). ใช้รายชื่อนี้เป็นจุดเริ่มลงพื้นที่ เพราะไม่ขึ้นกับว่าเลือกวัดแท็กซี่หรือ demand แบบไหน

- **ความสัมพันธ์กับ Supply.** persons_per_frame มี |Spearman| สูงสุด (rho 0.40, n=96). กล้อง 96 จุด ได้ R² เฉลี่ย -0.16 จาก 5/5 folds และ permutation importance สูงสุดคือ persons_per_frame (0.061 R²) ค่าเฉลี่ย R² อยู่ที่ศูนย์หรือต่ำกว่า จึงยังใช้โมเดลทำนายกับกล้องใหม่ในชุดทดสอบได้จำกัด. กทม. ใช้ฟีเจอร์ที่เด่นออกแบบการเก็บข้อมูลเพิ่มเพื่อทดสอบสาเหตุ

- **หลักฐานประกอบ.** กลุ่มมีจุดจอด 17 กล้อง มีมัธยฐาน 0.193 คัน/ภาพ ส่วนกลุ่มไม่มี 79 กล้อง มีมัธยฐาน 0.143 คัน/ภาพ (Mann–Whitney U=769.0, one-sided p=0.176) ผลยังให้หลักฐานไม่พอว่ากลุ่มมีจุดจอดมีอันดับ taxi_rate สูงกว่าในชุดนี้. พบ 9 เรื่องไม่ซ้ำ จาก 40 เรื่องเกี่ยวกับแท็กซี่ ใกล้ 10 กล้องที่มี supply สูงและมีพิกัด ในระยะ 1 กม. ตัวอย่าง ticket 2026-MY8TV2 หมวด จราจร|แท็กซี่ ห่างกล้อง 1103 0.26 กม.. กทม. ควรเปิดอ่านรายละเอียดร้องเรียนและตรวจจุดจอดจริงก่อนเลือกมาตรการ

<!-- time_patterns:start -->
## ช่วงเวลา วันหยุด และฝน (time_patterns.ipynb)

- **ช่วงเวลาของทั้งเมือง.** วันธรรมดาคนบนทางเท้าพีคที่ 08:00 น. แต่แท็กซี่พีคที่ 11:00 น. ชั่วโมงที่ดัชนีคนสูงกว่าแท็กซี่ชัดเจน (ช่วงความเชื่อมั่นไม่ทับกัน): 07, 08, 09, 17 น. แปลว่าช่วงเช้าตรู่และเย็นคือช่วงที่แท็กซี่ตามคนไม่ทัน ส่วนช่วงเที่ยงแท็กซี่เยอะเกินความต้องการ

- **ควรไปกี่โมง.** 83% ของกล้องขาดที่สุดในช่วงเริ่ม 07–09 น. และ 15% ช่วงเริ่ม 15 น. ขึ้นไป 5 คู่ที่ขาดที่สุด: 603 (Silom-Naradhiwas Intersection) 16:00–18:00 น.; 70 (Near Thanachart Bank Public Company Limited,Branch Bang Khunphrom on Sam Sen Road) 07:00–09:00 น.; 500 (Pra Tu Num Intersection) 08:00–10:00 น.; 68 (In front of bangkokbank Worachak Branch on Worachak Road) 07:00–09:00 น.; 118 (Ratchada-Sutthisan Intersection) 08:00–10:00 น.. จุดที่ควรไปช่วงเย็น: 603 (Silom-Naradhiwas Intersection) 16:00–18:00 น.; 1060 (In front of Sai Panya School, Krung Kasem Road) 15:00–17:00 น.; 301 (Aoo Tong Nok Intersection) 15:00–17:00 น.; 36 (Near the police box and BRT Ratchapruek Station on Ratchapruek Road) 16:00–18:00 น.

- **รายชั่วโมงเชื่อได้แค่ไหน.** แบ่งวันเป็น 2 ชุดแล้วคำนวณแยก ได้ Spearman 0.92 ทั้งตาราง รูปแบบรายชั่วโมงในกล้องเดียวกันตรงกันปานกลาง (ค่ากลาง rho 0.62) และชั่วโมงที่ดีที่สุดตรงกันภายใน ±1 ชม. 67% ของกล้อง gap เฉลี่ยรายชั่วโมงเรียงอันดับตรงกับผลเช้าเดิม (Spearman 0.97) จึงใช้ช่วงเวลาเป็นแนวทางได้ แต่ควรเผื่อ ±1 ชม.

- **เสาร์-อาทิตย์.** เมื่อคุมกล้องและชั่วโมงแล้ว คนเดินถนน -31% (95% CI -37% ถึง -26%, ตัดทีละวัน -32% ถึง -30%) แต่แท็กซี่ -6% (95% CI -13% ถึง +2%, ตัดทีละวัน -8% ถึง -3%) คนหายไปมากกว่าแท็กซี่ วันหยุดจึงแท็กซี่ขาดน้อยกว่าวันธรรมดา อันดับวันธรรมดากับวันหยุดคล้ายกัน (Spearman 0.90, Top 10 ซ้ำ 7/10) จุดที่ขาดมากขึ้นวันหยุด: 120 (Ratchada-Sutthisan Intersection) อันดับ 22→10; 576 (Bang Lamphu Intersection) อันดับ 17→8; 1362 (Nakhon Chai Si Intersection) อันดับ 11→7; จุดที่ขาดน้อยลงวันหยุด: 1060 (In front of Sai Panya School, Krung Kasem Road) อันดับ 10→20; 70 (Near Thanachart Bank Public Company Limited,Branch Bang Khunphrom on Sam Sen Road) อันดับ 2→11; 370 (Thewet Intersection) อันดับ 9→12

- **ฝนตก.** วันที่ฝน > 10 มม.: Fri 28 (13 มม.), Sat 29 (21 มม.), Mon 31 (14 มม.). แท็กซี่ +5% (95% CI -3% ถึง +12%, ตัดทีละวัน +1% ถึง +7%), เฉพาะเขียวเหลือง +5% (95% CI 0% ถึง +12%, ตัดทีละวัน +3% ถึง +8%), คน +3% (95% CI 0% ถึง +7%, ตัดทีละวัน +2% ถึง +5%), รถทั้งหมด +1% (95% CI 0% ถึง +3%, ตัดทีละวัน -1% ถึง +4%). ทิศทางเป็นแบบเดิมทุกครั้งที่ตัดวันออก แต่ช่วงความเชื่อมั่นยังคร่อม 0 จึงบอกได้แค่ว่ามีแนวโน้มเล็กน้อย ยังสรุปไม่ได้ มีข้อมูลแค่ 7 วันและฝนเป็นยอดทั้งวัน ผลนี้เป็นสมมติฐานที่ต้องเก็บข้อมูลเพิ่ม

<!-- time_patterns:end -->

## ข้อจำกัด

ภาพแยกไม่ได้ว่าแท็กซี่ว่างหรือมีผู้โดยสาร ชุดกล้องครอบคลุม 100 จุดบนถนนใหญ่ มุมและพื้นที่ในภาพต่างกัน ผลครอบคลุมชั่วโมง 07:00–17:59 และข้อมูล 1 สัปดาห์ จำนวนคนเดินถนนกับ POI เป็นตัวแทน demand และคะแนน z ยังขึ้นกับมุมกล้อง ชุดนับมือ 42 ภาพพบว่า YOLO หารถ 4 ล้อเจอ 67% (precision 0.96) หามอเตอร์ไซค์เจอเพียง 8% และกรอบ 'คน' เป็นคนเดินเท้าจริงแค่ 30% ที่เหลือส่วนใหญ่เป็นคนขี่มอเตอร์ไซค์ จึงตรวจ demand แบบไม่ใช้คนเดินถนนเพิ่มในหัวข้อ Robustness
