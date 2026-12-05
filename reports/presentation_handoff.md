# Taxi Gap Finder | สไลด์ บทพูด และส่งงาน

**สถานะ REAL — ผลจาก Gold ที่ notebook อ่านในรอบนี้**. ตารางจับคู่ตามหัวข้อที่ C รับผิดชอบ เปิดโครงสไลด์แล้วใช้แถวที่ตรงกับข้อความรอบช่อง [TBD]. กราฟอยู่ใน `reports/figures/`.

| ช่อง [TBD] ตามหัวข้อ | ตัวเลข / ข้อความสำหรับใส่ | ไฟล์ประกอบ |
|---|---|---|
| Classifier | 276 crops · taxi precision 0.917, recall 0.846, F1 0.880 · non-taxi precision 0.893, recall 0.943, F1 0.917 · FP 9, FN 18 · รูปที่ทายผิดและเปิดได้ 12 รูป | cv_confusion_matrix.png + cv_misclassified.png |
| Supply | ตรวจพบแท็กซี่ 8,833 ครั้งใน 44,423 ภาพ (0.199 คัน/ภาพ) และหลัง smoothing ค่า taxi_rate เปลี่ยนจากค่าดิบเป็นมัธยฐาน 0.003 คัน/ภาพ. morning 96/100 กล้องผ่านเกณฑ์, afternoon 96/100 กล้องผ่านเกณฑ์. | supply_smoothing.png |
| Demand | morning กล้อง 603 (Silom-Naradhiwas Intersection) มี demand 2.74 และคนเดินถนน 3.87 คน/ภาพ และ afternoon กล้อง 603 (Silom-Naradhiwas Intersection) มี demand 2.93 และคนเดินถนน 3.65 คน/ภาพ | demand_gap.png |
| Gap / Top 10 | morning กล้อง 603 (Silom-Naradhiwas Intersection) มี gap 3.80 และ taxi_rate 0.123 คัน/ภาพ ส่วน afternoon กล้อง 603 (Silom-Naradhiwas Intersection) มี gap 4.00 และ taxi_rate 0.161 คัน/ภาพ | gap_top10.png + demand_gap.png |
| Sensitivity | จาก 10 การเปรียบเทียบข้าม 2 ช่วงเวลา Spearman 0.94 ถึง 0.99 และ Jaccard Top 10 0.54 ถึง 1.00 | sensitivity.png |
| Robustness | yellow-green only (morning) Spearman 0.97, Top 10 ซ้ำ 10/10; yellow-green only (afternoon) Spearman 0.97, Top 10 ซ้ำ 10/10; taxi share (morning) Spearman 0.66, Top 10 ซ้ำ 5/10; taxi share (afternoon) Spearman 0.73, Top 10 ซ้ำ 8/10; POI-only demand (morning) Spearman 0.85, Top 10 ซ้ำ 5/10; POI-only demand (afternoon) Spearman 0.85, Top 10 ซ้ำ 3/10 | robustness.png |
| Consensus spots | morning: 500 (Pra Tu Num Intersection, 4/4), 603 (Silom-Naradhiwas Intersection, 4/4), 576 (Bang Lamphu Intersection, 3/4), 228 (In front of Klang Hospital on Luang Road, 3/4), 68 (In front of bangkokbank Worachak Branch on Worachak Road, 3/4), 70 (Near Thanachart Bank Public Company Limited,Branch Bang Khunphrom on Sam Sen Road, 3/4), 211 (Footbridge near Soi Ratchadaphisek 3 on Ratchadaphisek Road, 3/4), 118 (Ratchada-Sutthisan Intersection, 3/4); afternoon: 228 (In front of Klang Hospital on Luang Road, 4/4), 603 (Silom-Naradhiwas Intersection, 4/4), 68 (In front of bangkokbank Worachak Branch on Worachak Road, 3/4), 70 (Near Thanachart Bank Public Company Limited,Branch Bang Khunphrom on Sam Sen Road, 3/4), 301 (Aoo Tong Nok Intersection, 3/4), 1362 (Nakhon Chai Si Intersection, 3/4), 211 (Footbridge near Soi Ratchadaphisek 3 on Ratchadaphisek Road, 3/4), 500 (Pra Tu Num Intersection, 3/4), 118 (Ratchada-Sutthisan Intersection, 3/4) | data/gold/gap_consensus.csv |
| What attracts taxis | persons_per_frame มี ·Spearman· สูงสุด (rho 0.40, n=96). กล้อง 96 จุด ได้ R² เฉลี่ย -0.16 จาก 5/5 folds และ permutation importance สูงสุดคือ persons_per_frame (0.061 R²) ค่าเฉลี่ย R² อยู่ที่ศูนย์หรือต่ำกว่า จึงยังใช้โมเดลทำนายกับกล้องใหม่ในชุดทดสอบได้จำกัด. | taxi_features.png |
| Validation | กลุ่มมีจุดจอด 17 กล้อง มีมัธยฐาน 0.193 คัน/ภาพ ส่วนกลุ่มไม่มี 79 กล้อง มีมัธยฐาน 0.143 คัน/ภาพ (Mann–Whitney U=769.0, one-sided p=0.176) ผลยังให้หลักฐานไม่พอว่ากลุ่มมีจุดจอดมีอันดับ taxi_rate สูงกว่าในชุดนี้. พบ 9 เรื่องไม่ซ้ำ จาก 40 เรื่องเกี่ยวกับแท็กซี่ ใกล้ 10 กล้องที่มี supply สูงและมีพิกัด ในระยะ 1 กม. ตัวอย่าง ticket 2026-MY8TV2 หมวด จราจร·แท็กซี่ ห่างกล้อง 1103 0.26 กม.. | taxistand_validation.png |
| Insights / limitations | ภาพแยกไม่ได้ว่าแท็กซี่ว่างหรือมีผู้โดยสาร ชุดกล้องครอบคลุม 100 จุดบนถนนใหญ่ มุมและพื้นที่ในภาพต่างกัน ผลครอบคลุมชั่วโมง 07:00–17:59 และข้อมูล 1 สัปดาห์ จำนวนคนเดินถนนกับ POI เป็นตัวแทน demand และคะแนน z ยังขึ้นกับมุมกล้อง ชุดนับมือ 42 ภาพพบว่า YOLO หารถ 4 ล้อเจอ 67% (precision 0.96) หามอเตอร์ไซค์เจอเพียง 8% และกรอบ 'คน' เป็นคนเดินเท้าจริงแค่ 30% ที่เหลือส่วนใหญ่เป็นคนขี่มอเตอร์ไซค์ จึงตรวจ demand แบบไม่ใช้คนเดินถนนเพิ่มในหัวข้อ Robustness | reports/insights.md |

## บทพูดประมาณ 4 นาที

**0:00–0:25 · คำถาม**  
ส่วนของผมดูว่าในกรุงเทพฯ มีจุดไหนที่มีสัญญาณว่าคนน่าจะต้องการแท็กซี่ แต่กล้องเห็นแท็กซี่ผ่านน้อย เราเปรียบเทียบสองช่วง คือชั่วโมง 7 ถึง 11 และ 12 ถึง 17 เพราะระบบแยกสีรถทำงานได้ในช่วงที่มีแสง ผมจะอธิบายว่าเราวัดรถ วัดความต้องการ และตรวจความไวของอันดับอย่างไรครับ

**0:25–1:00 · Supply**  
เราเริ่มจากนับแท็กซี่ต่อภาพในแต่ละกล้องและช่วงเวลา ตรวจพบแท็กซี่ 8,833 ครั้งใน 44,423 ภาพ (0.199 คัน/ภาพ) และหลัง smoothing ค่า taxi_rate เปลี่ยนจากค่าดิบเป็นมัธยฐาน 0.003 คัน/ภาพ. จุดที่มีภาพน้อยอาจบังเอิญเห็นรถน้อยหรือมากไป เราเลยใช้ Gamma–Poisson ดึงค่าที่มาจากภาพน้อยเข้าหาค่าเฉลี่ยของช่วงนั้นมากขึ้น แต่ถ้ามีภาพต่ำกว่า 100 หรือเป็นกล้องที่ YOLO ตรวจจับได้ไม่ดี เราจะเว้นอันดับไว้ morning 96/100 กล้องผ่านเกณฑ์, afternoon 96/100 กล้องผ่านเกณฑ์ ครับ

**1:00–1:35 · Demand**  
ความต้องการมาจากสองส่วนที่ให้น้ำหนักเท่ากัน ส่วนแรกคือคนเดินถนนที่ตรวจได้ต่อภาพ ส่วนที่สองคือจุดโดยรอบในรัศมี 500 เมตร เช่น สถานี ห้าง และโรงพยาบาล เราแปลงคะแนนสถานที่ด้วย log1p ก่อน แล้วใช้ z-score แยกตามช่วงเวลาเพื่อให้เอาคนกับสถานที่มารวมกันได้ morning กล้อง 603 (Silom-Naradhiwas Intersection) มี demand 2.74 และคนเดินถนน 3.87 คน/ภาพ และ afternoon กล้อง 603 (Silom-Naradhiwas Intersection) มี demand 2.93 และคนเดินถนน 3.65 คน/ภาพ. คะแนนนี้ช่วยชี้จุดที่ควรไปนับคนรอรถเพิ่มเติมครับ

**1:35–2:10 · Gap**  
จากนั้นเราเอาคะแนน demand ที่ทำเป็น z-score มาลบด้วย z-score ของแท็กซี่ต่อภาพ ค่า gap สูงหมายถึงเมื่อเทียบกับกล้องอื่นในช่วงเดียวกัน จุดนั้นมี demand สูงเมื่อเทียบกับ supply ของตัวเอง morning กล้อง 603 (Silom-Naradhiwas Intersection) มี gap 3.80 และ taxi_rate 0.123 คัน/ภาพ ส่วน afternoon กล้อง 603 (Silom-Naradhiwas Intersection) มี gap 4.00 และ taxi_rate 0.161 คัน/ภาพ. เวลาอ่านกราฟ ให้ดูจุดที่อยู่เหนือเส้นทแยง เพราะจุดเหล่านั้นมีคะแนน demand สูงกว่าคะแนน supply เรานำอันดับมาวางแผนว่าจะไปสำรวจจุดไหนและช่วงไหนก่อนครับ

**2:10–2:42 · Sensitivity**  
อันดับอาจขึ้นกับวิธีตั้งน้ำหนัก จึงลองเพิ่มและลดน้ำหนักคนเดินถนน แล้วลองให้สถานที่ทุกประเภทมีน้ำหนักเท่ากันด้วย เราใช้ Spearman เช็กอันดับทั้งหมด และใช้ Jaccard เช็กว่ารายชื่อ 10 อันดับแรกซ้ำกันมากแค่ไหน จาก 10 การเปรียบเทียบข้าม 2 ช่วงเวลา Spearman 0.94 ถึง 0.99 และ Jaccard Top 10 0.54 ถึง 1.00. จุดที่ติดกลุ่มบนหลายแบบจะเป็นตัวเลือกสำรวจที่พึ่งน้ำหนักสูตรน้อยกว่าครับ

**2:42–3:22 · What attracts taxis**  
เราดูสองอย่าง คือ Spearman ทีละปัจจัย และ Random Forest ที่ทดสอบแยกกล้องเป็น 5 folds persons_per_frame มี |Spearman| สูงสุด (rho 0.40, n=96). กล้อง 96 จุด ได้ R² เฉลี่ย -0.16 จาก 5/5 folds และ permutation importance สูงสุดคือ persons_per_frame (0.061 R²) ค่าเฉลี่ย R² อยู่ที่ศูนย์หรือต่ำกว่า จึงยังใช้โมเดลทำนายกับกล้องใหม่ในชุดทดสอบได้จำกัด. เราทดสอบเรื่องจุดจอดจาก OSM เพิ่มด้วย กลุ่มมีจุดจอด 17 กล้อง มีมัธยฐาน 0.193 คัน/ภาพ ส่วนกลุ่มไม่มี 79 กล้อง มีมัธยฐาน 0.143 คัน/ภาพ (Mann–Whitney U=769.0, one-sided p=0.176) ผลยังให้หลักฐานไม่พอว่ากลุ่มมีจุดจอดมีอันดับ taxi_rate สูงกว่าในชุดนี้. กล้องมีประมาณหนึ่งร้อยจุด ตัวเลขนี้ใช้บอกความสัมพันธ์ในชุดข้อมูล ส่วนปัจจัยที่ทำให้รถมาเพิ่มต้องตรวจต่อในพื้นที่จริงครับ

**3:22–4:00 · Insight และข้อจำกัด**  
คนขับใช้ผลเพื่อเลือกช่วงเวลาทดลองวิ่งผ่านจุดที่ติดอันดับซ้ำเมื่อรถว่าง ส่วน กทม. ใช้เลือกจุดไปนับรถว่างและผู้โดยสารจริงก่อนพิจารณาจุดรับส่ง ภาพแยกไม่ได้ว่าแท็กซี่ว่างหรือมีผู้โดยสาร ชุดกล้องครอบคลุม 100 จุดบนถนนใหญ่ มุมและพื้นที่ในภาพต่างกัน ผลครอบคลุมชั่วโมง 07:00–17:59 และข้อมูล 1 สัปดาห์ จำนวนคนเดินถนนกับ POI เป็นตัวแทน demand และคะแนน z ยังขึ้นกับมุมกล้อง ชุดนับมือ 42 ภาพพบว่า YOLO หารถ 4 ล้อเจอ 67% (precision 0.96) หามอเตอร์ไซค์เจอเพียง 8% และกรอบ 'คน' เป็นคนเดินเท้าจริงแค่ 30% ที่เหลือส่วนใหญ่เป็นคนขี่มอเตอร์ไซค์ จึงตรวจ demand แบบไม่ใช้คนเดินถนนเพิ่มในหัวข้อ Robustness. ตำแหน่งที่ได้จึงเป็นรายชื่อสำหรับลงพื้นที่และเก็บหลักฐานเพิ่มครับ

## Checklist ส่งงาน · วันอาทิตย์ 6 ธ.ค. 2026

- [ ] ก่อนประมาณ 18:00 วันเสาร์ 5 ธ.ค. รัน notebook ถึงเซลล์ export ตรวจขึ้น REAL แล้วส่ง `data/gold/gap_scores.parquet` ให้ B พร้อมจำนวนกล้องที่ได้อันดับในแต่ละ slot
- [ ] รัน notebook ทั้งชุด ตรวจรูปจริง ชื่อไฟล์ผลลัพธ์ และตัวเลขใน PDF ให้ตรงกับรายงาน
- [ ] อัปโหลดวิดีโอ YouTube และตั้งเป็น Unlisted หรือ Public ตามเงื่อนไขรายวิชา
- [ ] ใส่ source code, สไลด์ PDF และไฟล์ข้อความลิงก์ YouTube ในโฟลเดอร์ Google Drive
- [ ] ตั้ง Google Drive เป็น `Anyone with the link → Viewer`
- [ ] เปิดหน้าต่าง incognito โดยออกจากบัญชี Google เปิดโฟลเดอร์ Drive และลองเปิด PDF, source code และลิงก์ YouTube จนวิดีโอเล่นได้
- [ ] ส่งลิงก์โฟลเดอร์ Drive ใน myCourseVille ตรวจสถานะการส่ง
- [ ] โพสต์ใน Discord `#project-showroom` แล้วเปิดลิงก์จากโพสต์อีกครั้ง

## ร่างโพสต์ Discord

**Taxi Gap Finder | 2110403 DSDE-CEDT**  
โปรเจกต์ของเราวิเคราะห์ภาพจากกล้อง CCTV กรุงเทพฯ โดยเทียบจำนวนแท็กซี่ต่อภาพกับคนเดินถนนและสถานที่โดยรอบ เพื่อหาจุดและช่วงเวลาที่ควรลงไปสำรวจความต้องการแท็กซี่เพิ่มเติม

สไลด์ PDF และ source code [ลิงก์ Google Drive]  
วิดีโอนำเสนอ [ลิงก์ YouTube]
