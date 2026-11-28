"""
ATMOS ERP - Seed data
Loads the live order book and a full working dataset for every module.
"""
import random
from datetime import date, timedelta, datetime

from models import (db, User, Client, Project, Milestone, Task, Document,
                    MeetingRoom, Meeting, StoreItem, StockMove, Vendor,
                    PurchaseOrder, Enquiry, Consignment, Site, SiteReport,
                    HSEIncident, Asset, AssetLog, Attendance, LeaveRequest,
                    Notification, Setting, ActivityLog,
                    CivilWork, Equipment, TimelineActivity, Announcement)

rnd = random.Random(1433)
TODAY = date.today()


def d(offset):
    return TODAY + timedelta(days=offset)


# --------------------------------------------------------------------------
# Live order book  (Job No, Category, Client, Scope, Capacity, Value INR Lakhs,
#                   Progress, Status, Site, State, Started days ago, Target days)
# --------------------------------------------------------------------------
ORDER_BOOK = [
    ("1433", "CBG", "Jaivamrit Energies LLP",
     "3 TPD CBG Plant on Turnkey Basis (Digester Package + Biogas Upgradation System + Booster Compressor + Civil Construction)",
     "3 TPD", 690.0, 62, "In Progress", "Halvad", "Gujarat", -175, 95),
    ("1434", "CBG", "Shivarth Krishi Bio Energy LLP",
     "3 TPD CBG Plant on Turnkey Basis (Digester Package + Biogas Upgradation System + Booster Compressor + Civil Construction)",
     "3 TPD", 705.0, 48, "In Progress", "Sanand", "Gujarat", -150, 130),
    ("1435", "N2", "Tailstorm Health INC DBA Medivant Healthcare",
     "36 CMH @99.99% PSA Nitrogen Plant", "36 CMH @ 99.99%", 58.0, 88,
     "In Progress", "Phoenix, Arizona", "USA (Export)", -120, 25),
    ("1436", "O2", "Indian Institute of Technology (Banaras Hindu University)",
     "5 CMH @91% PSA Oxygen Plant", "5 CMH @ 91%", 16.5, 100, "Completed",
     "Varanasi", "Uttar Pradesh", -210, -18),
    ("1437", "CBG", "Kesari Renewable Energy LLP",
     "3 TPD CBG Plant on Turnkey Basis (Digester Package + Biogas Upgradation System + Booster Compressor + Civil Construction)",
     "3 TPD", 698.0, 34, "In Progress", "Sikar", "Rajasthan", -110, 170),
    ("1439", "BGU", "OPLUS AGROVET PRODUCER COMPANY LTD",
     "750 CMH Two Stage Biogas Upgradation System", "750 CMH", 292.0, 71,
     "In Progress", "Baramati", "Maharashtra", -140, 60),
    ("1440", "BGU", "Natural Sugar & Allied Industries Ltd",
     "600 NCMH Two Stage Biogas Upgradation System", "600 NCMH", 248.0, 55,
     "In Progress", "Ranjani, Dharashiv", "Maharashtra", -125, 85),
    ("1443", "BGU", "Sundaram Fab Pvt Ltd",
     "150 CMH Two Stage Biogas Upgradation System", "150 CMH", 98.0, 42,
     "In Progress", "Coimbatore", "Tamil Nadu", -95, 105),
    ("1447", "BGU", "Shree Balaji BioCNG Pvt Ltd",
     "1000 CMH Two Stage Biogas Upgradation System", "1000 CMH", 368.0, 28,
     "In Progress", "Ludhiana", "Punjab", -70, 155),
    ("1448", "N2", "Ingersoll-Rand (India) Limited",
     "500 CMH @99.9% PSA Nitrogen Plant", "500 CMH @ 99.9%", 172.0, 66,
     "In Progress", "Naroda, Ahmedabad", "Gujarat", -100, 55),
    ("1451", "N2", "Badri Cotsyn Limited",
     "3 CMH @99.999% PSA Nitrogen Plant", "3 CMH @ 99.999%", 11.2, 92,
     "In Progress", "Jalna", "Maharashtra", -80, 12),
    ("1452", "N2", "Viaz Tyre",
     "70 NCMH @99.999% PSA Nitrogen Plant", "70 NCMH @ 99.999%", 64.0, 45,
     "In Progress", "Halol", "Gujarat", -65, 90),
    ("1438", "CBG", "Reeva Energy - Sangli", "6 TPD CBG Plant",
     "6 TPD", 1180.0, 39, "In Progress", "Sangli", "Maharashtra", -130, 190),
    ("1449", "CBG", "Darsh Bioenergy - Bharuch", "3 TPD CBG Plant",
     "3 TPD", 682.0, 22, "In Progress", "Bharuch", "Gujarat", -60, 205),
    ("1456", "CBG", "Axora Green Energy - Kadi", "9 TPD CBG Plant",
     "9 TPD", 1685.0, 12, "In Progress", "Kadi", "Gujarat", -35, 260),
    ("1453", "O2", "Atrium Healthcare - Pune",
     "30 Nm3/hr PSA Oxygen Plant", "30 Nm3/hr", 54.0, 74, "In Progress",
     "Pune", "Maharashtra", -85, 40),
    ("1458", "CBG", "Sohamvan Bioenergy - Morbi", "3 TPD CBG Plant",
     "3 TPD", 675.0, 8, "In Progress", "Morbi", "Gujarat", -22, 250),
    ("1459", "CBG", "Kasht Bhanjan Agro - Amreli", "3 TPD CBG Plant",
     "3 TPD", 688.0, 5, "Planning", "Amreli", "Gujarat", -12, 270),
]

STAFF = [
    # username, name, dept, designation, role, email
    ("mlakhani", "Montu Lakhani", "Management", "Manager", "manager", "montu.lakhani@atmospower.in"),
    ("dpandya", "Deep Pandya", "Sales & Marketing", "Sales & Marketing Executive", "employee", "deep.pandya@atmospower.in"),
    ("schauhan", "Sachin Chauhan", "Sales & Marketing", "Sales & Marketing Executive", "employee", "sachin.chauhan@atmospower.in"),
    ("ssolanki", "Sachin Solanki", "Purchase", "Purchase Executive", "employee", "sachin.solanki@atmospower.in"),
    ("ashish", "Ashish", "Design", "Design Engineer", "employee", "ashish@atmospower.in"),
    ("sekhar", "Sekhar", "HR", "HR Executive", "employee", "sekhar@atmospower.in"),
    ("rohit", "Rohit", "HR", "HR Executive", "employee", "rohit@atmospower.in"),
    ("arjunbhai", "Arjunbhai", "Accounting", "Accounts Executive", "employee", "arjunbhai@atmospower.in"),
]


# --------------------------------------------------------------------------
# Digester civil work sequence
# --------------------------------------------------------------------------
CIVIL_WORKS = [
    "Excavation Work",
    "Sand Filling Work",
    "PCC Work",
    "RCC Raft Casting",
    "RCC Wall Casting",
    "Internal Wall Plaster",
    "External Painting Work",
    "Backfilling Work",
]

CIVIL_CONTRACTORS = ["Shreeji Construction", "Maruti Infra", "Patel Civil Works",
                     "Umiya Buildcon", "Krishna Constructions"]

# --------------------------------------------------------------------------
# Equipment schedule for a 3 TPD CBG plant
# description, capacity, qty, make, scope, package, remark
# --------------------------------------------------------------------------
CBG_EQUIPMENT = [
    ("Water Pump for Slurry Preparation Tank", "", "1", "", "Atmos Power", "Slurry Preparation", ""),
    ("Agitators for Slurry Preparation Tank", "11 kW", "1", "APPL", "Atmos Power", "Slurry Preparation", ""),
    ("Feeding Pump for Digester Tank", "m3/hr / HP / kW", "1 W + 1 S", "NETZSCH / Vogelsang / Landia / CRI-MAN",
     "Atmos Power", "Digester",
     "Chopper pumps or macerator pumps with built-in cutter / grinder to be considered"),
    ("Agitators for Digester Tank", "17 kW", "5", "APPL", "Atmos Power", "Digester", ""),
    ("Agitator Accessories - Nozzle, Blanks, Mounting etc.", "", "1 Lot", "", "Atmos Power", "Digester", ""),
    ("Double Membrane Balloon for Digester Tank", "1500 m3", "1", "", "Atmos Power", "Digester", ""),
    ("Balloon Accessories - Centre Pole, Net, Blowers etc.", "", "1 Lot", "", "Atmos Power", "Digester", ""),
    ("Electric Heater for Digester Heating System", "", "1", "", "Atmos Power", "Digester", ""),
    ("Circulation Pumps for Heating System", "", "1 W + 1 S", "", "Atmos Power", "Digester", ""),
    ("Solid Liquid Separator", "", "1", "APPL", "Atmos Power", "Digester", ""),
    ("Piping and Valves as per Layout", "", "1 Lot", "", "Atmos Power", "Digester",
     "To be expanded as a BOM by the design team"),
    ("Biogas Flare System", "", "1", "", "Atmos Power", "Safety", ""),
    ("Biogas Purification System", "350 m3/hr Two Stage", "1", "APPL", "Atmos Power", "Upgradation",
     "Designed for 375 m3/hr for a 3 TPD plant, on the safer side"),
    ("Compressor for Grid Injection", "200 m3/hr @ 10 bar", "1", "CP / Jyotech / Kirloskar",
     "Atmos Power", "Compression", ""),
    ("Napier Harvester / Cutter", "", "1", "", "Client", "Feedstock", "Client scope"),
    ("Fire Fighting System", "", "1 Lot", "", "Client", "Safety", "Client scope"),
    ("Gas Odorizer", "", "1", "", "Client", "Compression", "Client scope"),
    ("Genset", "", "1", "", "Client", "Utilities", "Client scope"),
    ("Plant Lighting & CCTV", "", "1 Lot", "", "Client", "Utilities", "Client scope"),
    ("Weigh Bridge", "", "1", "", "Client", "Utilities", "Client scope"),
]

# --------------------------------------------------------------------------
# Expedited project timeline for a 3 TPD CBG project
# activity, scope, offset_start_days, duration_days
# --------------------------------------------------------------------------
CBG_TIMELINE = [
    ("Design & Drawing of Plant Layout including Detailed Engineering", "Atmos Power", 0, 45),
    ("Required Statutory Approvals", "Client", 0, 60),
    ("Land details and allocation for initiating activities", "Client", 0, 20),
    ("Water Supply (Borewell) & Power Supply for Initial Work (Civil Work, etc.)", "Client", 15, 30),
    ("High Tension - Grid power sanction and supply upto control room", "Client", 30, 120),
    ("Excavation of the Digester & Slurry Tank", "Atmos Power", 30, 25),
    ("Procurement of Steel, Concrete and other Civil Items", "Atmos Power", 35, 30),
    ("RCC Construction of Digester & Slurry Tank", "Atmos Power", 55, 75),
    ("Construction of Control Room and Foundations of Rotating Equipments, "
     "Shed for Purification & Booster Compressor", "Atmos Power", 90, 55),
    ("Construction of Napier Storage Lagoon, Admin Buildings, Fertilizer Room, "
     "Internal Roads, CCTV camera, street light, Boundary/Fencing", "Client", 90, 90),
    ("Raw Material Delivery for Storage & Sillaging at site", "Client", 150, 45),
    ("Procurement & Manufacturing of machineries/items for Digester package including "
     "agitators, balloon, feed pumps, motors, solid-liquid separator, piping, electrical "
     "and instruments", "Atmos Power", 45, 90),
    ("Inspection of machineries for Digester Package", "Atmos Power", 135, 12),
    ("Dispatch of Digester Package Machinery", "Atmos Power", 147, 10),
    ("Installation of Digester Package Machinery", "Atmos Power", 157, 35),
    ("Procurement & Manufacturing of machineries/items for Biogas Upgradation Plant",
     "Atmos Power", 60, 110),
    ("Procurement of Gas Monitoring items - Gas Analyzers, Flow Transmitters etc.",
     "Atmos Power", 120, 45),
    ("Procurement & Installation of Firefighting system, gas odorizing system and "
     "fertilizer treatment machinery", "Client", 150, 45),
    ("Procurement of Booster Compressor", "Atmos Power", 110, 70),
    ("Dispatch of Purification System and Compressor", "Atmos Power", 180, 12),
    ("Installation of Purification System and Compressor", "Atmos Power", 192, 30),
    ("Laying of Gas Pipeline/Grid and Connecting to Compressor", "Client", 195, 35),
    ("Plant Commissioning (Feeding)", "Atmos Power", 225, 15),
    ("Plant Commissioning (Gas Generation)", "Atmos Power", 240, 20),
]

MILESTONE_SETS = {
    "CBG": [("Basic Engineering & P&ID Release", 8), ("Civil Design & Foundation Drawings", 7),
            ("Digester Civil Construction", 15), ("Digester Package Fabrication", 15),
            ("Biogas Upgradation Skid Manufacturing", 15), ("Booster Compressor Procurement", 10),
            ("Dispatch to Site", 8), ("Erection & Piping", 12),
            ("Commissioning & PG Test", 10)],
    "BGU": [("Basic Engineering & P&ID Release", 10), ("Membrane Module Procurement", 18),
            ("Skid Fabrication & Piping", 22), ("Compressor & Dryer Procurement", 15),
            ("Instrumentation & Control Panel", 12), ("FAT & Dispatch", 10),
            ("Erection & Commissioning", 13)],
    "N2": [("Design Approval & GA Drawing", 12), ("PSA Vessel Fabrication", 20),
           ("CMS / Zeolite Charging", 15), ("Air Compressor & Dryer Integration", 15),
           ("Skid Assembly & Internal Testing", 18), ("Dispatch & Installation", 10),
           ("Commissioning & Purity Validation", 10)],
    "O2": [("Design Approval & GA Drawing", 12), ("PSA Vessel Fabrication", 20),
           ("Zeolite Charging", 15), ("Air Compressor & Dryer Integration", 15),
           ("Skid Assembly & Internal Testing", 18), ("Dispatch & Installation", 10),
           ("Commissioning & Purity Validation", 10)],
}

ITEM_TYPE_MAP = {
    "Membrane & Media": "Raw Material",
    "Mechanical": "Capital Item",
    "Valves": "Bought Out",
    "Instrumentation": "Bought Out",
    "Electrical & Panel": "Bought Out",
    "Piping": "Raw Material",
    "Civil": "Raw Material",
    "Consumables": "Consumable",
    "Safety": "Consumable",
}

STORE_ITEMS = [
    ("AP-MEM-001", "Gas Separation Membrane Module 6\" x 40\"", "Membrane & Media", "Nos", 14, 6, 385000, "R-A1"),
    ("AP-MEM-002", "Gas Separation Membrane Module 4\" x 40\"", "Membrane & Media", "Nos", 22, 8, 245000, "R-A2"),
    ("AP-MED-010", "Carbon Molecular Sieve (CMS) - N2 Grade", "Membrane & Media", "Kg", 1850, 800, 620, "R-B1"),
    ("AP-MED-011", "Zeolite Molecular Sieve 13X - O2 Grade", "Membrane & Media", "Kg", 940, 500, 540, "R-B2"),
    ("AP-MED-012", "Activated Carbon - H2S Removal Grade", "Membrane & Media", "Kg", 3200, 1500, 185, "R-B3"),
    ("AP-MED-013", "Iron Oxide Media for H2S Scrubber", "Membrane & Media", "Kg", 2400, 1200, 96, "R-B4"),
    ("AP-VLV-101", "SS316 Pneumatic Angle Seat Valve DN50", "Valves", "Nos", 46, 20, 18500, "R-C1"),
    ("AP-VLV-102", "SS304 Butterfly Valve DN100 Wafer Type", "Valves", "Nos", 62, 25, 6400, "R-C2"),
    ("AP-VLV-103", "PSA Switching Valve DN80 (High Cycle)", "Valves", "Nos", 12, 8, 74000, "R-C3"),
    ("AP-VLV-104", "Pressure Safety Valve 1/2\" 16 Bar SS", "Valves", "Nos", 38, 15, 9200, "R-C4"),
    ("AP-VLV-105", "Non Return Valve DN65 CI", "Valves", "Nos", 27, 12, 4100, "R-C5"),
    ("AP-INS-201", "Mass Flow Meter DN50 (Biogas Service)", "Instrumentation", "Nos", 8, 4, 168000, "R-D1"),
    ("AP-INS-202", "Pressure Transmitter 0-16 Bar 4-20mA", "Instrumentation", "Nos", 34, 15, 21500, "R-D2"),
    ("AP-INS-203", "Temperature Transmitter PT100 with Thermowell", "Instrumentation", "Nos", 41, 18, 12800, "R-D3"),
    ("AP-INS-204", "Online CH4 / CO2 Gas Analyser", "Instrumentation", "Nos", 5, 3, 425000, "R-D4"),
    ("AP-INS-205", "Oxygen Purity Analyser (Paramagnetic)", "Instrumentation", "Nos", 4, 2, 268000, "R-D5"),
    ("AP-INS-206", "Nitrogen Purity Analyser 99.999%", "Instrumentation", "Nos", 6, 3, 232000, "R-D6"),
    ("AP-PIP-301", "SS304 Seamless Pipe 4\" Sch40 (6 Mtr)", "Piping", "Mtr", 480, 200, 3850, "Y-01"),
    ("AP-PIP-302", "SS304 Seamless Pipe 2\" Sch40 (6 Mtr)", "Piping", "Mtr", 620, 250, 1960, "Y-02"),
    ("AP-PIP-303", "MS ERW Pipe 6\" Sch40 IS1239", "Piping", "Mtr", 340, 150, 2450, "Y-03"),
    ("AP-PIP-304", "SS304 Pipe Fitting Elbow 4\" 90 Deg", "Piping", "Nos", 190, 80, 1250, "R-E1"),
    ("AP-PIP-305", "Flange SS304 4\" #150 Slip On", "Piping", "Nos", 240, 100, 1480, "R-E2"),
    ("AP-GSK-401", "Spiral Wound Gasket 4\" #150", "Consumables", "Nos", 320, 150, 460, "R-F1"),
    ("AP-GSK-402", "Nitrile Rubber Gasket Sheet 3mm", "Consumables", "Sqm", 85, 40, 1150, "R-F2"),
    ("AP-ELE-501", "PLC CPU Module (Compact Series)", "Electrical & Panel", "Nos", 7, 4, 96000, "R-G1"),
    ("AP-ELE-502", "HMI Touch Panel 10 inch", "Electrical & Panel", "Nos", 9, 4, 62000, "R-G2"),
    ("AP-ELE-503", "VFD 15 KW 3 Phase", "Electrical & Panel", "Nos", 11, 5, 48500, "R-G3"),
    ("AP-ELE-504", "MCCB 250A 4 Pole", "Electrical & Panel", "Nos", 16, 6, 18900, "R-G4"),
    ("AP-ELE-505", "Cable Armoured 3.5C x 70 Sqmm", "Electrical & Panel", "Mtr", 780, 300, 640, "Y-04"),
    ("AP-MEC-601", "Submersible Slurry Pump 7.5 HP", "Mechanical", "Nos", 6, 3, 138000, "R-H1"),
    ("AP-MEC-602", "Digester Agitator Gearbox 5.5 KW", "Mechanical", "Nos", 4, 2, 216000, "R-H2"),
    ("AP-MEC-603", "Dosing Pump 50 LPH", "Mechanical", "Nos", 13, 6, 42000, "R-H3"),
    ("AP-MEC-604", "Twin Lobe Blower 500 CMH", "Mechanical", "Nos", 3, 2, 385000, "R-H4"),
    ("AP-CIV-701", "HDPE Geomembrane Liner 1.5mm", "Civil", "Sqm", 2400, 1000, 285, "Y-05"),
    ("AP-CIV-702", "Epoxy Coating for Digester Internal", "Civil", "Ltr", 460, 200, 720, "Y-06"),
    ("AP-SAF-801", "Safety Helmet with Chin Strap", "Safety", "Nos", 145, 60, 420, "R-J1"),
    ("AP-SAF-802", "Gas Detector Portable (CH4 / H2S)", "Safety", "Nos", 12, 8, 34500, "R-J2"),
    ("AP-SAF-803", "Safety Harness Full Body Double Hook", "Safety", "Nos", 38, 20, 2850, "R-J3"),
    ("AP-CON-901", "Welding Electrode SS308L 3.15mm", "Consumables", "Kg", 340, 150, 780, "R-K1"),
    ("AP-CON-902", "Argon Gas Cylinder 7 Cum", "Consumables", "Nos", 18, 10, 3200, "Y-07"),
]

VENDORS = [
    ("Kirloskar Pneumatic Co. Ltd", "Compressors", "S. Kulkarni", "sales@kpcl.co.in", "020-27100000", "Pune", 5),
    ("Evonik Fibres GmbH (India Rep)", "Membrane Modules", "R. Sharma", "india@evonik-mem.com", "022-66770000", "Mumbai", 5),
    ("Ingersoll Rand India Ltd", "Air Compressors", "A. Nair", "irindia@irco.com", "020-30300000", "Ahmedabad", 4),
    ("Zeochem India Pvt Ltd", "Molecular Sieves", "P. Menon", "sales@zeochem.in", "080-41100000", "Bengaluru", 4),
    ("Endress+Hauser India", "Instrumentation", "V. Rane", "info@in.endress.com", "022-61310000", "Mumbai", 5),
    ("Siemens Ltd - Automation", "PLC & Automation", "K. Iyer", "automation@siemens.in", "022-39677000", "Mumbai", 4),
    ("Jindal SAW Ltd", "Pipes & Fittings", "M. Agarwal", "sales@jindalsaw.com", "011-26188000", "Delhi", 4),
    ("Shreeji Fabricators", "Job Work Fabrication", "B. Patel", "shreejifab@gmail.com", "079-25890011", "Ahmedabad", 4),
    ("Gujarat Engg Works", "Vessel Fabrication", "H. Trivedi", "gew.fab@gmail.com", "079-22820055", "Odhav, Ahmedabad", 3),
    ("Precision Valves India", "Valves", "D. Kapoor", "sales@precisionvalves.in", "0161-2440000", "Ludhiana", 4),
    ("Grundfos Pumps India", "Pumps", "S. Rajan", "sales@grundfos.in", "044-45966800", "Chennai", 5),
    ("Sintex-BAPL Ltd", "Tanks & Liners", "N. Shah", "info@sintex-bapl.com", "02762-284000", "Kalol", 4),
    ("Honeywell Analytics India", "Gas Detection", "T. Fernandes", "ha.india@honeywell.com", "022-67193000", "Mumbai", 4),
    ("VRV Asia Pacific Pvt Ltd", "Cryogenic & Storage", "G. Deshmukh", "sales@vrvasia.com", "0265-2630000", "Vadodara", 3),
]

ASSETS = [
    ("AP-AST-001", "CNC Plasma Cutting Machine", "Plant Machinery", "Messer Griesheim MG-3000", "MG3000-4471", 4850000, 12, "Works - Bay 1", "In Use"),
    ("AP-AST-002", "Hydraulic Press Brake 100T", "Plant Machinery", "Hindustan HPB-100", "HPB-2291", 2260000, 15, "Works - Bay 1", "In Use"),
    ("AP-AST-003", "Plate Rolling Machine 3000mm", "Plant Machinery", "Isitan 4R-3000", "ISN-8830", 3140000, 15, "Works - Bay 2", "In Use"),
    ("AP-AST-004", "TIG Welding Machine 400A", "Welding Equipment", "ESAB Origo Tig 4300i", "ESB-11204", 285000, 10, "Works - Bay 2", "In Use"),
    ("AP-AST-005", "MIG Welding Machine 500A", "Welding Equipment", "Lincoln Electric PW455M", "LIN-77315", 342000, 10, "Works - Bay 2", "In Use"),
    ("AP-AST-006", "Submerged Arc Welding Set", "Welding Equipment", "ADOR Auto-SAW 1000", "ADR-5590", 620000, 12, "Works - Bay 3", "Under Maintenance"),
    ("AP-AST-007", "EOT Crane 10 MT Double Girder", "Material Handling", "Electromech DG-10", "EM-4412", 3850000, 20, "Works - Bay 1", "In Use"),
    ("AP-AST-008", "Forklift 3 Ton Diesel", "Material Handling", "Godrej GX 300", "GDJ-9082", 1450000, 10, "Works - Yard", "In Use"),
    ("AP-AST-009", "Hydra Crane 14 Ton", "Material Handling", "ACE FX 140", "ACE-3311", 2980000, 12, "Site - Sanand", "In Use"),
    ("AP-AST-010", "Helium Leak Detector", "Testing Instrument", "Pfeiffer ASM 340", "PFR-2205", 1850000, 10, "QA Lab", "In Use"),
    ("AP-AST-011", "Ultrasonic Thickness Gauge", "Testing Instrument", "Olympus 38DL Plus", "OLY-6621", 265000, 8, "QA Lab", "In Use"),
    ("AP-AST-012", "Portable Gas Chromatograph", "Testing Instrument", "Agilent 990 Micro GC", "AGL-4470", 2240000, 10, "QA Lab", "In Use"),
    ("AP-AST-013", "Hydro Test Pump 100 Bar", "Testing Instrument", "Wagner HTP-100", "WGR-1180", 186000, 10, "Works - Bay 3", "Idle"),
    ("AP-AST-014", "Diesel Generator Set 250 KVA", "Utility", "Cummins C250D5P", "CUM-8845", 1780000, 15, "Works - Utility", "In Use"),
    ("AP-AST-015", "Air Compressor 30 HP Screw", "Utility", "ELGi EN22", "ELG-3390", 780000, 12, "Works - Utility", "In Use"),
    ("AP-AST-016", "Tata Winger 13 Seater", "Vehicle", "Tata Winger 3488", "GJ01KA4471", 1620000, 8, "Head Office", "In Use"),
    ("AP-AST-017", "Mahindra Bolero Pickup", "Vehicle", "Bolero Maxx Pik-Up", "GJ01LB9920", 985000, 8, "Works - Yard", "In Use"),
    ("AP-AST-018", "Toyota Innova Crysta", "Vehicle", "Innova Crysta GX", "GJ01MC1108", 2150000, 8, "Head Office", "In Use"),
    ("AP-AST-019", "Server - Dell PowerEdge T350", "IT Equipment", "Dell PowerEdge T350", "DL-SRV-2291", 465000, 6, "Server Room", "In Use"),
    ("AP-AST-020", "Design Workstation (i9 / RTX)", "IT Equipment", "HP Z4 G5", "HPZ-7741", 285000, 6, "Design Office", "In Use"),
    ("AP-AST-021", "Laptop - Lenovo ThinkPad E14 (x8)", "IT Equipment", "Lenovo ThinkPad E14", "LNV-BATCH-08", 640000, 5, "Head Office", "In Use"),
    ("AP-AST-022", "Total Station Survey Instrument", "Testing Instrument", "Leica TS07", "LCA-5512", 745000, 10, "Site - Sangli", "In Use"),
    ("AP-AST-023", "Scaffolding Set (200 Sqm)", "Site Equipment", "Standard Cuplock", "SCF-BATCH-11", 420000, 10, "Site - Baramati", "In Use"),
    ("AP-AST-024", "Welding Rectifier Portable (x4)", "Welding Equipment", "ADOR Champ 400", "ADR-BATCH-04", 296000, 10, "Site - Halvad", "In Use"),
]


def seed_all():
    """Populate a fresh database."""
    # ---------------- Users ----------------
    admin = User(username="Admin", emp_code="ATM-ADM-001",
                 full_name="System Administrator", email="erp@atmospower.in",
                 phone="+91 79 4032 5500", role="admin", department="Management",
                 designation="ERP Administrator", date_of_joining=d(-1600))
    admin.set_password("Atmos@123")
    db.session.add(admin)

    users = [admin]
    for i, (uname, name, dept, desig, role, email) in enumerate(STAFF, start=1):
        u = User(username=uname, emp_code=f"ATM-{100 + i}", full_name=name,
                 email=email, phone=f"+91 9{rnd.randint(600000000, 899999999)}",
                 role=role, department=dept, designation=desig,
                 date_of_joining=d(-rnd.randint(200, 2400)))
        u.set_password("Emp@123")
        db.session.add(u)
        users.append(u)
    db.session.flush()

    by_dept = {}
    for u in users:
        by_dept.setdefault(u.department, []).append(u)
    managers = [u for u in users if u.role in ("manager", "admin")]
    # Jobs sit with the people who actually run them - management and design -
    # never with the system administrator or the back-office departments.
    job_owners = [u for u in users
                  if u.department in ("Management", "Design")
                  and u.username != "Admin"] or managers
    site_team = by_dept.get("Management", managers)

    # ---------------- Vendors ----------------
    vendors = []
    for name, cat, cp, email, phone, city, rating in VENDORS:
        v = Vendor(name=name, category=cat, contact_person=cp, email=email,
                   phone=phone, city=city, rating=rating,
                   gstin=f"24{rnd.randint(10000, 99999)}{rnd.choice('ABCDEFGH')}{rnd.randint(1000, 9999)}Z{rnd.randint(1, 9)}")
        db.session.add(v)
        vendors.append(v)
    db.session.flush()

    # ---------------- Clients + Projects ----------------
    projects = []
    for (job, cat, client_name, scope, capacity, size_rank, prog, status,
         loc, state, start_off, target_off) in ORDER_BOOK:
        cl = Client(name=client_name, contact_person=rnd.choice(
            ["Mr. R. Patel", "Mr. S. Deshmukh", "Ms. A. Krishnan", "Mr. V. Singh",
             "Mr. J. Mehta", "Mr. P. Reddy", "Mr. N. Gohil"]),
            email=f"projects@{client_name.split()[0].lower().replace('-', '')}.com",
            phone=f"+91 9{rnd.randint(600000000, 899999999)}",
            city=loc, state=state, segment=cat)
        db.session.add(cl)
        db.session.flush()

        p = Project(job_no=job, category=cat, client_id=cl.id, client_name=client_name,
                    scope=scope, capacity=capacity, status=status,
                    progress=prog, site_location=loc, state=state,
                    po_date=d(start_off - 12), start_date=d(start_off),
                    target_date=d(target_off),
                    priority=("High" if size_rank > 600 else "Medium" if size_rank > 100 else "Low"),
                    manager_id=rnd.choice(job_owners).id,
                    stage=("Commissioning" if prog >= 90 else "Erection" if prog >= 70
                           else "Manufacturing" if prog >= 40 else "Procurement"
                           if prog >= 20 else "Engineering"),
                    remarks="")
        db.session.add(p)
        projects.append(p)
    db.session.flush()


    # ---------------- Civil work, equipment schedule and timeline ----------------
    for p in projects:
        start_off = (p.start_date - TODAY).days
        prog = p.progress or 0

        # --- Digester civil work (CBG and BGU jobs build tanks on site) ---
        if p.category in ("CBG", "BGU"):
            structures = ["Digester", "Slurry Preparation Tank"] if p.category == "CBG" else ["Slurry Preparation Tank"]
            contractor = rnd.choice(CIVIL_CONTRACTORS)
            for structure in structures:
                base = start_off + (30 if structure == "Digester" else 55)
                for i, activity in enumerate(CIVIL_WORKS, start=1):
                    dur = rnd.randint(6, 16)
                    ps = base + sum(rnd.randint(7, 15) for _ in range(i - 1))
                    pe = ps + dur
                    # civil runs ahead of overall job progress
                    civil_prog = max(0, min(100, int((prog * 1.6) - (i - 1) * 11)))
                    if civil_prog >= 100:
                        st, ap, ae = "Completed", d(ps + rnd.randint(-2, 3)), d(pe + rnd.randint(-3, 5))
                        civil_prog = 100
                    elif civil_prog > 0:
                        st, ap, ae = "In Progress", d(ps + rnd.randint(-2, 4)), None
                        if pe < 0:
                            st = "Delayed"
                    else:
                        st, ap, ae = "Pending", None, None
                    db.session.add(CivilWork(
                        project_id=p.id, structure=structure, sn=i, activity=activity,
                        contractor=contractor, planned_start=d(ps), planned_end=d(pe),
                        actual_start=ap, actual_end=ae, progress=civil_prog, status=st,
                        remarks=""))

        # --- Equipment schedule (full list for CBG, trimmed for other lines) ---
        if p.category == "CBG":
            eq_list = CBG_EQUIPMENT
        elif p.category == "BGU":
            eq_list = [e for e in CBG_EQUIPMENT
                       if e[5] in ("Upgradation", "Compression", "Safety", "Utilities")]
        else:
            eq_list = [e for e in CBG_EQUIPMENT if e[5] in ("Compression", "Utilities", "Safety")]

        for i, (desc, cap, qty, make, escope, package, remark) in enumerate(eq_list, start=1):
            if escope == "Client":
                est = "Not Started" if prog < 40 else ("Ordered" if prog < 70 else "Installed")
            else:
                if prog >= 85:
                    est = "Installed"
                elif prog >= 70:
                    est = "Dispatched"
                elif prog >= 55:
                    est = "Inspected"
                elif prog >= 35:
                    est = "Under Manufacturing"
                elif prog >= 18:
                    est = "Ordered"
                else:
                    est = "Not Started"
            db.session.add(Equipment(
                project_id=p.id, sn=i, description=desc, capacity=cap, qty=qty,
                make=make, scope=escope, package=package,
                status=est, remark=remark,
                vendor_id=(rnd.choice(vendors).id if escope == "Atmos Power" and vendors else None)))

        # --- Post-PO execution timeline ---
        if p.category == "CBG":
            tl = CBG_TIMELINE
        else:
            tl = [t for t in CBG_TIMELINE if "Digester" not in t[0] and "Napier" not in t[0]]
        for i, (activity, tscope, off, dur) in enumerate(tl, start=1):
            ps, pe = start_off + off, start_off + off + dur
            if pe < 0 and prog > 25:
                st, aprog = "Completed", 100
                ae = d(pe + rnd.randint(-4, 9))
            elif ps < 0 <= pe:
                st, aprog, ae = "In Progress", rnd.randint(25, 85), None
            elif pe < 0:
                st, aprog, ae = "Delayed", rnd.randint(10, 60), None
            else:
                st, aprog, ae = "Pending", 0, None
            db.session.add(TimelineActivity(
                project_id=p.id, sn=i, activity=activity, scope=tscope,
                planned_start=d(ps), planned_end=d(pe), actual_end=ae,
                status=st, progress=aprog, remarks=""))
    db.session.flush()

    # ---------------- Milestones ----------------
    for p in projects:
        ms_set = MILESTONE_SETS[p.category]
        span = max((p.target_date - p.start_date).days, 30)
        cum = 0
        for idx, (name, wt) in enumerate(ms_set):
            cum += wt
            planned = p.start_date + timedelta(days=int(span * cum / 100))
            if p.progress >= cum:
                st, actual = "Completed", planned - timedelta(days=rnd.randint(-6, 9))
            elif p.progress >= cum - ms_set[idx][1]:
                st, actual = "In Progress", None
            else:
                st, actual = "Pending", None
            if st != "Completed" and planned < TODAY:
                st = "Delayed"
            db.session.add(Milestone(project_id=p.id, name=name, weightage=wt,
                                     planned_date=planned, actual_date=actual, status=st))

    # ---------------- Sites ----------------
    sites = []
    for p in projects:
        if p.progress < 15 or p.state == "USA (Export)":
            continue
        st = ("Closed" if p.status == "Completed" else
              "Commissioning" if p.progress >= 85 else
              "Active" if p.progress >= 35 else "Mobilising")
        s = Site(name=f"{p.client_name.split(' - ')[0][:36]} Site", project_id=p.id,
                 location=p.site_location, state=p.state,
                 incharge_id=rnd.choice(site_team).id,
                 mobilised_on=p.start_date + timedelta(days=rnd.randint(20, 60)),
                 target_completion=p.target_date,
                 manpower=(0 if st == "Closed" else rnd.randint(8, 42)),
                 progress=max(0, p.progress - rnd.randint(0, 8)),
                 status=st,
                 current_activity=rnd.choice([
                     "Digester RCC wall casting in progress",
                     "Skid erection and structural alignment",
                     "Membrane skid interconnecting piping",
                     "Compressor foundation grouting",
                     "Cable laying and panel termination",
                     "Hydro testing of gas holder",
                     "Insulation and painting works",
                     "Pre-commissioning checks and loop testing"]))
        db.session.add(s)
        sites.append(s)
    db.session.flush()

    # ---------------- Daily progress reports ----------------
    for s in sites:
        if s.status == "Closed":
            continue
        for back in range(0, 9):
            rd = d(-back)
            if rd.weekday() == 6:
                continue
            db.session.add(SiteReport(
                site_id=s.id, report_date=rd,
                manpower=max(0, s.manpower + rnd.randint(-5, 5)),
                weather=rnd.choice(["Clear", "Clear", "Cloudy", "Hot", "Light Rain"]),
                work_done=rnd.choice([
                    "Completed 18 Cum RCC pour for digester raft foundation.",
                    "Erected 2 nos membrane skids and aligned with base frame.",
                    "Completed 62 inch-dia of SS304 pipe welding, 4 joints offered for DPT.",
                    "Compressor shifted to foundation and levelled within 0.05mm/m.",
                    "Laid 240 mtr of armoured cable from MCC to field junction boxes.",
                    "Hydro test of gas holder completed at 1.5x design pressure, no leaks.",
                    "Applied primer coat on structural steel - 145 Sqm covered.",
                    "Loop checking completed for 22 nos field instruments."]),
                planned_next=rnd.choice([
                    "Shuttering for digester wall lift-2.",
                    "Interconnecting piping between skid and compressor.",
                    "Radiography of 6 nos butt joints.",
                    "Panel termination and power-on checks.",
                    "Continue insulation works on hot gas line."]),
                issues=rnd.choice([
                    "", "", "", "Crane availability delayed by half day.",
                    "Client power supply not yet energised at MCC.",
                    "Rain stoppage for 2 hrs in afternoon.",
                    "Shortage of 4 nos flanges - raised urgent indent to stores."]),
                safety_note=rnd.choice([
                    "Toolbox talk conducted, 100% PPE compliance.",
                    "Height work permit issued for 3 workmen.",
                    "Confined space entry permit closed after work.",
                    "Fire watch deployed during hot work."]),
                progress=s.progress - rnd.randint(0, back),
                reported_by=s.incharge_id))

    # ---------------- HSE ----------------
    hse_types = ["Near Miss", "Unsafe Act", "Unsafe Condition", "First Aid", "Property Damage"]
    for i in range(9):
        s = rnd.choice(sites)
        db.session.add(HSEIncident(
            ref_no=f"HSE-{TODAY.year}-{100 + i}", site_id=s.id,
            incident_date=d(-rnd.randint(1, 75)),
            incident_type=rnd.choice(hse_types),
            severity=rnd.choice(["Low", "Low", "Low", "Medium", "Medium", "High"]),
            description=rnd.choice([
                "Workman observed working at height without harness anchorage.",
                "Gas cylinder found unsecured near welding area.",
                "Minor cut on hand while handling MS plate edge - first aid given.",
                "Scaffolding plank found loose at 3rd lift.",
                "Temporary cable laid across access road without protection.",
                "Grinding operation without face shield observed.",
                "Small hydraulic oil spill near hydra crane parking."]),
            corrective_action=rnd.choice([
                "Work stopped, anchorage point provided, toolbox talk repeated.",
                "Cylinder secured with chain; storage area demarcated.",
                "First aid administered; edge protection provided on stacked plates.",
                "Scaffolding re-inspected and green tag re-issued.",
                "Cable rerouted overhead with proper support.",
                "PPE issued and site induction refreshed."]),
            status=rnd.choice(["Closed", "Closed", "Closed", "Open", "Under Review"]),
            reported_by=rnd.choice(site_team).id))

    # ---------------- Store items & moves ----------------
    store_items = []
    for code, name, cat, uom, qty, minl, _rate, rack in STORE_ITEMS:
        it = StoreItem(item_code=code, name=name, category=cat, uom=uom,
                       quantity=qty, opening_qty=qty, min_level=minl,
                       rack_location=rack,
                       item_type=ITEM_TYPE_MAP.get(cat, "Consumable"),
                       vendor_id=rnd.choice(vendors).id,
                       hsn_code=str(rnd.randint(84140000, 85049000)))
        db.session.add(it)
        store_items.append(it)
    db.session.flush()

    for i in range(140):
        it = rnd.choice(store_items)
        mt = rnd.choice(["IN", "OUT", "OUT"])
        q = round(max(1, it.min_level * rnd.uniform(0.05, 0.35)), 2)
        db.session.add(StockMove(
            item_id=it.id, move_type=mt, quantity=q,
            ref_no=(f"GRN-{TODAY.year}-{1000 + i}" if mt == "IN" else f"MIS-{TODAY.year}-{2000 + i}"),
            project_id=(rnd.choice(projects).id if mt == "OUT" else None),
            move_date=d(-rnd.randint(0, 88)),
            handled_by=rnd.choice(by_dept.get("Stores", managers)).id,
            remarks=("Received against PO" if mt == "IN" else "Issued for site dispatch")))
    db.session.flush()

    # Reconcile closing stock so that opening + received - consumed = balance on hand
    for it in store_items:
        got = sum(mv.quantity for mv in StockMove.query.filter_by(
            item_id=it.id, move_type="IN").all())
        used = sum(mv.quantity for mv in StockMove.query.filter_by(
            item_id=it.id, move_type="OUT").all())
        balance = (it.opening_qty or 0) + got - used
        if balance < 0:                      # never let the ledger go negative
            it.opening_qty = round((it.opening_qty or 0) - balance + 5, 2)
            balance = round((it.opening_qty or 0) + got - used, 2)
        it.quantity = round(balance, 2)
    db.session.flush()

    # ---------------- Purchase orders ----------------
    for i in range(26):
        p = rnd.choice(projects)
        v = rnd.choice(vendors)
        po_date = d(-rnd.randint(5, 150))
        db.session.add(PurchaseOrder(
            po_no=f"APPL/PO/{TODAY.year}/{300 + i}", vendor_id=v.id, project_id=p.id,
            description=rnd.choice([
                "Supply of gas separation membrane modules as per technical datasheet",
                "Biogas booster compressor with motor and base frame",
                "SS304 seamless pipes and fittings as per BOM",
                "PLC and HMI with panel accessories",
                "Molecular sieve charging material",
                "Field instrumentation package - transmitters and analysers",
                "Fabrication job work for digester package",
                "Twin lobe blower with acoustic enclosure",
                "Structural steel supply for skid base frame"]),
            po_date=po_date, delivery_date=po_date + timedelta(days=rnd.randint(25, 75)),
            status=rnd.choice(["Released", "Released", "Partially Received",
                               "Received", "Received", "Draft"]),
            raised_by=rnd.choice(by_dept.get("Procurement", managers)).id))

    # ---------------- Logistics ----------------
    transporters = ["VRL Logistics Ltd", "TCI Freight", "Gati-KWE", "Safexpress",
                    "Bhagyalaxmi Roadlines", "Om Sai Transport", "Ahmedabad Cargo Movers"]
    for i in range(30):
        p = rnd.choice(projects)
        disp = d(-rnd.randint(0, 100))
        exp = disp + timedelta(days=rnd.randint(2, 9))
        if exp < TODAY:
            status = rnd.choice(["Delivered", "Delivered", "Delivered", "Delayed"])
            delivered = exp + timedelta(days=rnd.randint(0, 4)) if status == "Delivered" else None
        else:
            status, delivered = rnd.choice(["In Transit", "In Transit", "Planned"]), None
        db.session.add(Consignment(
            lr_no=f"LR-{TODAY.year}-{4500 + i}", project_id=p.id,
            description=rnd.choice([
                "Biogas upgradation skid - 1 unit (ODC)",
                "PSA vessel set with internals - 2 nos",
                "Booster compressor package with accessories",
                "SS piping spools - 34 nos bundles",
                "Control panel and instrumentation crate",
                "Digester agitator assembly with gearbox",
                "Structural steel members for skid platform",
                "Membrane modules - temperature controlled",
                "Site consumables and safety equipment"]),
            transporter=rnd.choice(transporters),
            vehicle_no=f"GJ{rnd.randint(1, 27):02d}{rnd.choice('ABCDGHJKTUVWX')}{rnd.choice('ABCDEFGHJK')}{rnd.randint(1000, 9999)}",
            driver_name=rnd.choice(["Ramesh Bhai", "Sanjay Kumar", "Iqbal Shaikh",
                                    "Devendra Yadav", "Mahesh Rathod", "Suresh Chavan"]),
            driver_phone=f"+91 9{rnd.randint(600000000, 899999999)}",
            from_location="Atmos Power Works, Ahmedabad",
            to_location=f"{p.site_location}, {p.state}",
            dispatch_date=disp, expected_date=exp, delivered_date=delivered,
            gross_weight=round(rnd.uniform(0.8, 24.0), 2),
            packages=rnd.randint(1, 18),
            eway_bill=str(rnd.randint(100000000000, 999999999999)),
            status=status))

    # ---------------- Assets ----------------
    assets = []
    for code, name, cat, mm, sn, _cost, life, loc, status in ASSETS:
        pd_ = d(-rnd.randint(180, 2900))
        a = Asset(asset_code=code, name=name, category=cat, make_model=mm,
                  serial_no=sn, purchase_date=pd_, useful_life=life, location=loc, status=status,
                  condition=rnd.choice(["Good", "Good", "Good", "Fair", "Excellent"]),
                  assigned_to=rnd.choice(users).id,
                  warranty_upto=pd_ + timedelta(days=rnd.choice([365, 730, 1095])),
                  next_service=d(rnd.randint(-20, 120)))
        db.session.add(a)
        assets.append(a)
    db.session.flush()

    for a in assets:
        for _ in range(rnd.randint(1, 3)):
            ld = d(-rnd.randint(20, 400))
            db.session.add(AssetLog(
                asset_id=a.id, log_date=ld,
                log_type=rnd.choice(["Preventive Maintenance", "Breakdown Repair",
                                     "Calibration", "Inspection"]),
                description=rnd.choice([
                    "Routine servicing, lubrication and filter replacement.",
                    "Calibration certificate renewed with NABL traceability.",
                    "Replaced worn contactor and checked control wiring.",
                    "Annual load test and safety inspection completed.",
                    "Hydraulic hose replacement and pressure check."]),
                done_by=rnd.choice(["In-house Maintenance", "OEM Service Team",
                                    "Third Party AMC"]),
                next_due=ld + timedelta(days=rnd.choice([90, 180, 365]))))

    # ---------------- Meeting rooms & meetings ----------------
    rooms = [
        MeetingRoom(name="Board Room", capacity=16, location="Head Office - 2nd Floor",
                    facilities="65\" Display, VC System, Whiteboard"),
        MeetingRoom(name="Engineering Discussion Room", capacity=8,
                    location="Head Office - 1st Floor", facilities="Projector, Plotter Access"),
        MeetingRoom(name="Client Meeting Room", capacity=10, location="Head Office - Ground",
                    facilities="Display, Refreshment Service"),
        MeetingRoom(name="Works Conference Room", capacity=12, location="Works - Admin Block",
                    facilities="Display, Site Drawings Board"),
        MeetingRoom(name="Virtual Room A (Online)", capacity=100, location="Online",
                    facilities="Video conferencing link"),
    ]
    for r in rooms:
        db.session.add(r)
    db.session.flush()

    slots = [("09:30", "10:30"), ("11:00", "12:00"), ("12:00", "13:00"),
             ("14:30", "15:30"), ("16:00", "17:00"), ("17:00", "18:00")]
    m_types = ["Internal Review", "Client Review", "Kick-off Meeting", "Design Review",
               "Vendor Discussion", "Site Coordination", "Safety Review", "Management Review"]
    for i in range(34):
        p = rnd.choice(projects)
        md = d(rnd.randint(-12, 26))
        s_, e_ = rnd.choice(slots)
        mt = rnd.choice(m_types)
        db.session.add(Meeting(
            title=f"{mt} - {p.job_no} {p.client_name.split(' - ')[0][:30]}",
            agenda=rnd.choice([
                "Review of engineering deliverables and drawing approval status.",
                "Progress review against baseline schedule and recovery plan.",
                "Discussion on vendor offers and technical bid evaluation.",
                "Site readiness, mobilisation plan and manpower deployment.",
                "Commissioning schedule and performance guarantee test protocol.",
                "Review of pending client approvals and payment milestones.",
                "Safety performance review and corrective action closure."]),
            meeting_date=md, start_time=s_, end_time=e_,
            room_id=rnd.choice(rooms).id,
            mode=rnd.choice(["In Person", "In Person", "Video Call", "Site Visit"]),
            meeting_type=mt, project_id=p.id,
            organizer_id=rnd.choice(managers).id,
            attendees=", ".join(rnd.sample([u.full_name for u in users[1:]], rnd.randint(3, 6))),
            status=("Completed" if md < TODAY else "Scheduled")))

    # ---------------- Tasks ----------------
    task_titles = [
        "Release GA drawing for client approval",
        "Float enquiry for booster compressor package",
        "Complete P&ID revision after HAZOP comments",
        "Prepare BOM for membrane skid piping",
        "Follow up pending PO with vendor",
        "Submit QAP for client approval",
        "Arrange third party inspection for PSA vessels",
        "Update project schedule with site progress",
        "Prepare commissioning spares list",
        "Coordinate crane mobilisation for skid unloading",
        "Verify GST invoice details for dispatch",
        "Compile O&M manual for handover",
        "Close pending NCR raised in QA audit",
        "Prepare monthly progress report for client",
        "Collect balance payment against dispatch milestone",
        "Conduct safety induction for new site workmen",
    ]
    for i in range(46):
        p = rnd.choice(projects)
        due = d(rnd.randint(-16, 40))
        status = rnd.choice(["Open", "Open", "In Progress", "In Progress",
                             "Completed", "Completed", "On Hold"])
        db.session.add(Task(
            title=rnd.choice(task_titles), project_id=p.id,
            description=f"Reference job {p.job_no} - {p.client_name}.",
            assigned_to=rnd.choice(users[1:]).id, created_by=admin.id,
            due_date=due, priority=rnd.choice(["High", "Medium", "Medium", "Low", "Critical"]),
            status=status))

    # ---------------- Documents ----------------
    doc_cats = ["P&ID", "GA Drawing", "Process Datasheet", "QAP", "O&M Manual",
                "Foundation Drawing", "Electrical SLD", "Test Certificate", "Inspection Report"]
    for i in range(40):
        p = rnd.choice(projects)
        c = rnd.choice(doc_cats)
        db.session.add(Document(
            doc_no=f"AP/{p.job_no}/{c.split()[0][:3].upper()}/{rnd.randint(101, 199)}",
            title=f"{c} - {p.capacity} {p.category} Plant",
            category=c, project_id=p.id,
            revision=f"R{rnd.randint(0, 3)}",
            status=rnd.choice(["Approved", "Approved", "For Approval",
                               "Under Review", "Approved with Comments"]),
            issued_on=d(-rnd.randint(5, 200)),
            uploaded_by=rnd.choice(by_dept.get("Design & Engineering", managers)).id,
            file_name=f"AP_{p.job_no}_{c.replace(' ', '_')}.pdf"))

    # ---------------- Enquiries / pipeline ----------------
    leads = [
        ("Shree Ganesh Agro Industries", "CBG", "5 TPD CBG plant on turnkey basis", 1050),
        ("Maharashtra Milk Federation", "BGU", "500 CMH biogas upgradation system", 215),
        ("Tirupati Pharmaceuticals Ltd", "N2", "120 CMH @99.99% PSA nitrogen plant", 82),
        ("Sardar Patel Medical College", "O2", "50 Nm3/hr PSA oxygen plant", 74),
        ("Green Fuel Energy Pvt Ltd", "CBG", "10 TPD CBG plant with feedstock handling", 1780),
        ("Nandini Distilleries", "BGU", "800 CMH upgradation with CO2 recovery", 340),
        ("Rajkot Auto Components", "N2", "45 NCMH @99.999% nitrogen generator", 46),
        ("Vidarbha Sugar Mills Ltd", "CBG", "6 TPD press mud based CBG plant", 1140),
        ("Deccan Poultry Farms LLP", "CBG", "3 TPD poultry litter CBG plant", 715),
        ("Apex Steel Treatment Works", "N2", "250 CMH @99.9% nitrogen plant", 128),
    ]
    for i, (co, cat, req, val) in enumerate(leads):
        ed = d(-rnd.randint(5, 120))
        db.session.add(Enquiry(
            company=co, contact_person=rnd.choice(
                ["Mr. A. Deshpande", "Mr. K. Rao", "Ms. S. Iyer", "Mr. B. Chaudhary",
                 "Mr. T. Naik", "Mr. H. Solanki"]),
            phone=f"+91 9{rnd.randint(600000000, 899999999)}",
            email=f"info@{co.split()[0].lower()}.co.in",
            category=cat, requirement=req,
            stage=rnd.choice(["Enquiry", "Offer Submitted", "Offer Submitted",
                              "Negotiation", "Won", "Lost"]),
            source=rnd.choice(["Website", "Exhibition - IBET", "Reference",
                               "Cold Call", "Existing Client"]),
            owner_id=rnd.choice(by_dept.get("Sales & Marketing", managers)).id,
            enquiry_date=ed, next_followup=d(rnd.randint(1, 30)),
            remarks="Technical offer under discussion."))

    # ---------------- Attendance & leave ----------------
    for back in range(0, 21):
        ad = d(-back)
        if ad.weekday() == 6:
            continue
        for u in users:
            st = rnd.choices(["Present", "Site Duty", "Leave", "Absent", "Half Day"],
                             weights=[70, 18, 6, 3, 3])[0]
            db.session.add(Attendance(
                user_id=u.id, att_date=ad, status=st,
                in_time=(("09:%02d" % rnd.randint(0, 40))
                         if st in ("Present", "Site Duty", "Half Day") else None),
                out_time=(("18:%02d" % rnd.randint(0, 50)) if st in ("Present", "Site Duty")
                          else ("13:30" if st == "Half Day" else None)),
                work_location=("Project Site" if st == "Site Duty" else "Head Office")))

    for i in range(14):
        u = rnd.choice(users[1:])
        f = d(rnd.randint(-40, 30))
        days = rnd.randint(1, 5)
        db.session.add(LeaveRequest(
            user_id=u.id,
            leave_type=rnd.choice(["Casual Leave", "Sick Leave", "Privilege Leave", "Comp Off"]),
            from_date=f, to_date=f + timedelta(days=days - 1), days=days,
            reason=rnd.choice(["Family function", "Medical treatment", "Personal work",
                               "Out of station travel", "Recovering from fever"]),
            status=rnd.choice(["Approved", "Approved", "Pending", "Pending", "Rejected"]),
            approver_id=rnd.choice(managers).id))

    # ---------------- Notifications ----------------
    notes = [
        ("Job 1435 Medivant PSA N2 plant is due for dispatch in 5 days.", "warning", "/projects"),
        ("Low stock alert: 4 items have fallen below minimum level.", "danger", "/store"),
        ("Consignment LR-4512 delivered at Baramati site.", "success", "/logistics"),
        ("Preventive maintenance due for SAW welding set (AP-AST-006).", "warning", "/assets"),
        ("New enquiry received from Green Fuel Energy Pvt Ltd - 10 TPD CBG.", "info", "/procurement/enquiries"),
        ("Monthly progress report for July is pending submission.", "info", "/reports"),
    ]
    for msg, lvl, link in notes:
        db.session.add(Notification(user_id=admin.id, message=msg, level=lvl, link=link,
                                    created_at=datetime.utcnow() - timedelta(hours=rnd.randint(1, 70))))

    # ---------------- Announcements ----------------
    mgr = next((u for u in users if u.role == "manager"), admin)
    hr_user = next((u for u in users if u.department == "HR"), admin)
    for title, body, cat, prio, aud, poster, start_off, end_off, pin in [
        ("Safety stand-down: working at height",
         "Following a near miss at one of our sites last week, all work at height is to stop "
         "for a fifteen minute toolbox talk at the start of each shift.\n\n"
         "Site in-charges are to confirm full body harness inspection records are current before "
         "any scaffold or dome work resumes. Report anything that looks wrong. We would far "
         "rather lose an hour than a person.",
         "Safety", "Urgent", "All", admin, -3, 25, True),
        ("Diwali holiday schedule",
         "The works and head office will remain closed for the Diwali break. Site teams on "
         "commissioning duty will follow a separate roster which their site in-charge will "
         "circulate.\n\nApply for any additional leave around these dates through the HR module "
         "so that we can plan cover in advance.",
         "Holiday", "Important", "All", hr_user, -8, 60, True),
        ("New job booked: 9 TPD CBG plant at Kadi",
         "We have received the purchase order for a 9 TPD compressed biogas plant. This is the "
         "largest CBG job on our books to date.\n\nDetailed engineering has started and the "
         "equipment schedule is being built up now. Well done to everyone who worked on the offer.",
         "Achievement", "Normal", "All", mgr, -12, None, False),
        ("Purchase requisitions to go through the ERP",
         "With effect from the start of next month, all purchase requisitions must be raised in "
         "the ERP against a job number. Requisitions sent by email or on paper will be returned.\n\n"
         "This lets us tie material cost back to the job it was consumed on, which we currently "
         "cannot do reliably.",
         "Policy", "Important", "All", admin, -5, None, False),
        ("Stores stock take this weekend",
         "A full physical stock take will be carried out across all racks. The stores module will "
         "stay open for viewing but please do not post any receipts or issues until the count is "
         "signed off on Monday morning.",
         "Maintenance", "Normal", "Stores", admin, -2, 6, False),
        ("Design review cadence moving to Tuesdays",
         "The weekly design review moves to Tuesday mornings so that it sits ahead of the "
         "production planning meeting rather than after it. Calendar invites have been updated.",
         "General", "Normal", "Design", mgr, -6, None, False),
        ("ERP training for new joiners",
         "A one hour walkthrough of the ERP will be held for anyone who has joined in the last "
         "quarter, covering the project file, stores entries and filing a daily progress report.\n\n"
         "Bring a laptop. Existing staff who want a refresher are welcome.",
         "General", "Normal", "All", hr_user, 4, 30, False),
    ]:
        db.session.add(Announcement(
            title=title, body=body, category=cat, priority=prio, audience=aud,
            posted_by=poster.id, publish_from=d(start_off),
            expires_on=(d(end_off) if end_off is not None else None),
            is_pinned=pin, is_active=True,
            created_at=datetime.utcnow() - timedelta(days=abs(start_off))))

    # ---------------- Settings ----------------
    for k, v in [
        ("company_name", "Atmos Power Pvt Ltd"),
        ("company_tagline", "Committed to the Environment"),
        ("company_address", "Plot No. 315, Phase-II, GIDC Vatva, Ahmedabad - 382445, Gujarat, India"),
        ("company_phone", "+91 79 4032 5500"),
        ("company_email", "info@atmospower.in"),
        ("company_website", "https://www.atmospower.in/"),
        ("company_gstin", "24AABCA1234K1ZP"),
        ("financial_year", f"{TODAY.year}-{str(TODAY.year + 1)[2:]}"),
    ]:
        db.session.add(Setting(key=k, value=v))

    db.session.add(ActivityLog(user_id=admin.id, username="Admin", module="System",
                               action="Database initialised with live order book",
                               ip_address="127.0.0.1"))
    db.session.commit()
