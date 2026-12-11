"""Generates the sample documents (all content is fictional, written for testing RoboMind AI)."""
from pathlib import Path

from docx import Document
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

OUT = Path(__file__).parent

RA200 = """RoboArm RA-200 Maintenance Manual

1. Safety
Always switch off the controller and lock out the 48 V DC supply before opening any cover. Wait 5 minutes for the capacitors to discharge. Never enter the work envelope while the arm is in automatic mode. The emergency stop circuit must be tested at every start-up.

2. Technical Specifications
The RA-200 is a six-axis industrial robot arm. Payload is 8 kg at the tool flange. Maximum reach is 910 mm. Repeatability is plus or minus 0.03 mm. The supply voltage is 48 V DC and the protection rating is IP54. The arm weighs 27 kg.

3. Maintenance Schedule
Grease the reduction gears of axes 1 to 3 every 2000 operating hours using Moly-Grease G2, 12 g per axis. Check the timing belt tension of axes 4 to 6 every 500 hours; the correct tension is 45 N. Replace the encoder backup battery every 18 months, even if no warning has appeared.

4. Torque Specifications
Base mounting bolts M6 must be tightened to 10 N·m. Base mounting bolts M8 must be tightened to 24 N·m. The tool flange screws M5 are tightened to 5.5 N·m. Always use a calibrated torque wrench and tighten in a cross pattern.

5. Error Codes
E101 - Motor overcurrent on an axis. Switch off, inspect the motor cable for shorts or damaged insulation, and measure winding resistance before restarting.
E204 - Encoder battery low. Replace the battery within 7 days and do not power down the controller until it is replaced, otherwise the axis position is lost and calibration must be repeated.
E310 - Emergency stop circuit open. Check that both emergency stop channels are closed and that the safety fence door switch is engaged.
E402 - Joint position deviation. This usually indicates a loose timing belt or excessive backlash. Check belt tension (45 N) and inspect the reduction gear for wear.

6. Calibration Procedure
First move the arm to the zero pose using the teach pendant in manual mode at reduced speed. Second, align the zero marks on every joint. Third, open the Calibration menu and select Set Zero Position. Fourth, save the parameters and restart the controller. Finally, verify the position by moving to the test point TP1 and measuring the deviation, which must stay below 0.1 mm.
"""

NAV = [
    ("h", "NavBot N5 Troubleshooting Guide"),
    ("h2", "1. Platform Overview"),
    ("p", "The NavBot N5 is an autonomous mobile robot for indoor logistics. It uses a 270 degree LiDAR with a range of 25 m, wheel odometry and an IMU. The robot is powered by a 24 V 20 Ah LiFePO4 battery. The maximum speed is 1.5 m/s and the nominal payload is 150 kg."),
    ("h2", "2. Battery and Charging"),
    ("p", "The robot automatically returns to its dock when the battery falls to 20 percent. Charging uses a 5 A charger and takes about 4 hours from 20 to 100 percent. If docking fails three times in a row, the robot stops and raises the alarm DOCK_FAIL. Clean the charging contacts with isopropyl alcohol and check the dock alignment marks."),
    ("h2", "3. Localization Problems"),
    ("p", "Localization is lost when the LiDAR scan no longer matches the stored map. Common causes are a dirty LiDAR window, new objects in the corridor, long featureless walls and highly reflective surfaces such as glass or polished steel. Clean the LiDAR window with a microfiber cloth first. If the problem persists, update the map using the Remap function and reduce the speed to 0.8 m/s in the affected zone."),
    ("h2", "4. Safety Fields"),
    ("p", "The safety laser scanner uses dynamic protective fields. At speeds below 0.5 m/s the stop field is 0.4 m. At 1.0 m/s the stop field extends to 0.8 m. At the maximum speed of 1.5 m/s the stop field is 1.2 m. The warning field is always 0.5 m larger than the stop field."),
    ("h2", "5. Fault Table"),
    ("t", [["Alarm", "Meaning", "Action"],
           ["LOC_LOST", "Localization lost", "Clean LiDAR, check map, remap zone"],
           ["DOCK_FAIL", "Docking failed 3 times", "Clean contacts, check dock marks"],
           ["WHEEL_SLIP", "Wheel odometry mismatch above 15 percent", "Inspect wheels and floor surface, recalibrate odometry"],
           ["BATT_LOW", "Battery under 10 percent", "Charge immediately, robot stops moving"]]),
]

FR_PAGES = [
    ("Guide de mise en service du servo-contrôleur SM-40", [
        "1. Présentation",
        "Le servo-contrôleur SM-40 pilote des moteurs synchrones à aimants permanents pour les axes de robots. La tension d'alimentation est comprise entre 24 V et 48 V en courant continu. Le courant nominal est de 10 A et le courant de crête atteint 30 A pendant 2 secondes.",
        "2. Communication",
        "La communication utilise un bus CAN à 1 Mbit/s. Chaque contrôleur doit avoir une adresse unique comprise entre 1 et 127. Une résistance de terminaison de 120 ohms doit être placée aux deux extrémités du bus. Le codeur du moteur a une résolution de 17 bits.",
    ]),
    ("Réglage de la boucle de courant et de vitesse", [
        "3. Procédure de réglage",
        "Commencez par régler le gain proportionnel de la boucle de courant à une faible valeur, puis augmentez-le jusqu'à l'apparition de oscillations et réduisez-le de 30 pour cent. Ensuite, réglez le gain intégral de la boucle de vitesse. Le temps d'intégration recommandé est de 20 ms pour un moteur de moins de 1 kW. Enfin, activez le filtre anti-résonance si le moteur émet un sifflement.",
        "4. Limites de protection",
        "Le contrôleur coupe la sortie lorsque la température du radiateur dépasse 85 °C. La protection de sous-tension se déclenche en dessous de 20 V. Le seuil de surintensité est réglé par défaut à 32 A.",
    ]),
    ("Défauts et dépannage", [
        "5. Codes de défaut",
        "F01 - Surchauffe du radiateur. Vérifiez le ventilateur et la température ambiante, puis laissez refroidir pendant 10 minutes avant de redémarrer.",
        "F02 - Sous-tension du bus continu. Vérifiez l'alimentation et la section des câbles. Une chute de tension sous charge indique souvent un câble trop long.",
        "F07 - Erreur de communication CAN. Vérifiez les résistances de terminaison de 120 ohms, le blindage du câble et l'unicité des adresses.",
        "6. Maintenance",
        "Nettoyez le radiateur tous les 6 mois. Vérifiez le serrage des bornes à 1,2 N·m une fois par an.",
    ]),
]


def main():
    (OUT / "RA200_maintenance_manual.txt").write_text(RA200, encoding="utf-8")

    d = Document()
    for kind, content in NAV:
        if kind == "h":
            d.add_heading(content, 0)
        elif kind == "h2":
            d.add_heading(content, 2)
        elif kind == "p":
            d.add_paragraph(content)
        else:
            t = d.add_table(rows=len(content), cols=3)
            t.style = "Table Grid"
            for r, row in enumerate(content):
                for c, val in enumerate(row):
                    t.cell(r, c).text = val
    d.save(OUT / "NavBot_N5_troubleshooting.docx")

    styles = getSampleStyleSheet()
    story = []
    for i, (title, paras) in enumerate(FR_PAGES):
        story.append(Paragraph(title, styles["Title"]))
        for p in paras:
            story += [Paragraph(p, styles["Heading3"] if p[:2].strip(".").isdigit() or p[0].isdigit() and len(p) < 40 else styles["BodyText"]), Spacer(1, 6)]
        if i < len(FR_PAGES) - 1:
            story.append(PageBreak())
    SimpleDocTemplate(str(OUT / "SM40_guide_servo_fr.pdf"), pagesize=A4).build(story)


if __name__ == "__main__":
    main()
