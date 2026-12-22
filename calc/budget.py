#!/usr/bin/env python3
"""Push force, traction, motor operating point, energy budget, solar yield,
charge-temperature window and battery box for the solar curtain robot.

Run:  python3 calc/budget.py > docs/calculations.md

Every input is tagged:
  [DS]  = from a datasheet / maker page (link in docs/parts.md)
  [EST] = estimate, not measured. Test before trusting.
"""
import math

G = 9.81

# ---------------------------------------------------------------- inputs
LOAD_KG = 1.0               # design load on the rings: a light curtain with the battery box on it
MU_RING_LOW, MU_RING_HIGH = 0.2, 0.6   # [EST] rings on painted metal rod. Nylon on steel 0.4 (tables); steel on steel dry higher
ROBOT_DRAG_N = 1.0          # [EST] rolling drag of the robot itself (idlers + roller under ~20 N clamp)
MARGIN = 1.5                # design margin on push force
TRAVEL_M = 1.0              # [EST] travel per open or close (example window)
MOVES_PER_DAY = 2           # one open + one close

# drive roller: two O-rings 16 x 3 on a hub, 12 mm apart, rod sits between them
ORING_CS = 3.0              # [DS] O-ring 16 x 3 (ISO 3601 metric size)
R_TORUS = 10.0              # O-ring centre-line radius when seated (groove dia 17 mm, 6 % stretch)
RING_SPACING = 12.0
MU_TRACTION = 0.6           # [EST] NBR rubber on painted steel. No table value found; measure.
ARM_PIVOT_TO_ROLLER = 32.0  # swing arm geometry (cad/curtain_robot.py)
CONTACT_ABOVE_PIVOT = 15.4  # roller-rod contact height above the pivot axis

# motor: Pololu 298:1 HPCB 6V with 12 CPR encoder (#5199 / #5198)
V_NOM = 6.0                 # [DS]
N0_NOM_RPM = 110.0          # [DS] no-load speed at 6 V
I0_NOM_A = 0.15             # [DS] no-load current at 6 V
T_STALL_NOM_KGCM = 3.4      # [DS] stall torque at 6 V ("theoretical")
I_STALL_NOM_A = 1.5         # [DS] stall current at 6 V
T_LIMIT_KGCM = 2.0          # [DS] Pololu: recommended instantaneous torque limit for this gearbox
KGCM = 0.0980665            # N*m per kg*cm

# electronics, sleep
I_SLEEP_UA = {
    "XIAO ESP32C6 deep sleep (3.8 V on BAT pads) [DS]": 15.0,
    "bq25185 battery quiescent IQ_BAT typ [DS]": 4.0,
    "cell protection circuit (PCM) [EST]": 4.0,
    "battery divider 2 x 2.2 Mohm at 3.7 V": 3.7 / 4.4,
    "DRV8838 sleep (logic supply off) [DS]": 0.03,
}
PWR_LED_MA = (3.7 - 2.1) / 1.0   # green PWR LED on the charger board: SYS -> LED -> 1 k -> GND (schematic). Vf 2.1 V [EST]
POLL_S, POLL_MA = 2.0, 80.0      # [EST] one Wi-Fi wake + hub exchange. RX is 78 mA, TX peaks 252-354 mA [DS]
MOVE_MCU_MA = 30.0               # [EST] MCU awake (no radio) while the motor runs; modem-sleep 17-38 mA [DS]

# battery
CELLS_MAH = {"Adafruit 1781 pack, 2200 mAh [DS]": 2200, "3350 mAh 18650 (SwitchBot size) [DS]": 3350}
USABLE = 0.8                # [EST] usable fraction between charger cut-off (3.0 V) and full

# solar: 6 V 1 W panel 110 x 60 mm, linear charger => battery gets ~panel current
PANEL_IMP_MA = 167.0        # [DS] at 1000 W/m2
CHARGER_IQ_IN_MA = 0.75     # [DS] bq25185 input quiescent while the panel is up
SUN_HOURS_CHARGER_ON = 8.0  # [EST] hours per day with enough light to wake the charger
DERATE = 0.30               # [EST] glass + frosting + incidence angle (0.6) x shading by frame/curtain (0.5)
# PVGIS-SARAH2, PVcalc, vertical plane (slope 90), one example site, rounded to 0.1 kWh/m2/day, Jan..Dec  [DS]. Put in the values for your own site
PVGIS = {
    "South": [3.7, 4.1, 3.9, 3.3, 2.9, 2.6, 2.8, 3.6, 4.3, 4.1, 3.7, 3.7],
    "East":  [1.4, 2.0, 2.5, 3.1, 3.6, 3.7, 3.8, 3.6, 3.1, 2.2, 1.6, 1.4],
    "West":  [1.6, 2.1, 2.7, 3.2, 3.7, 4.1, 4.3, 3.9, 3.3, 2.3, 1.6, 1.4],
    "North": [0.5, 0.6, 0.8, 1.1, 1.5, 1.8, 1.6, 1.0, 0.8, 0.7, 0.5, 0.4],
}

# charger NTC input (bq25185 TS/MR)
I_TS_UA = 38.0              # [DS] ITSMR typ
V_HOT, V_COLD = 0.115, 1.0075   # [DS] typ trip voltages
NTC_R25, NTC_B = 10_000.0, 3435.0   # [DS] the NTC the chip is built for
CELL_CHARGE_C = (0, 45)     # [DS] Samsung INR18650-35E: charge 0 to 45 C (typical Li-ion limit)
V_BUTTON = 0.090            # [DS] below this the charger takes the pin for a pressed off-button

# battery box: the cell hangs on a cable on the room side of the curtain
CABLE_MAX_M = 1.0
FLOOR_M, SPARE_M = 1.6, 1.8 # the box must end this high above the floor; cable length = height of the rod minus SPARE_M
BELOW_ROD_M, BELOW_CABLE_M = 0.030, 0.154   # cable hole under the rod's axis; plug, pigtail and box under the end of the cable
R_CORE = 0.039              # [DS] ohm per m of one 0.5 mm2 core (LiYY 4 x 0.5). The 20 AWG cores of the USB cable have 0.034
R_NTC_CORE = 0.237          # [DS] ohm per m of one 28 AWG core
R_FUSE = 0.0295             # [DS] Littelfuse PICO II, 3 A, cold
R_PLUG = 0.0012             # [DS] Amass XT30(2+2), one contact
R_CELL = 0.11               # [EST] cell, its protection circuit and leads
V_LIMIT_V1, V_LIMIT = 3.35, 3.45    # firmware: no move below this resting voltage (v1: cell inside the robot; now)
BOX_G = {"cell": 48, "printed box and cap": 30, "1 m of cable": 38, "plug, fuse, screws, 8 clips": 8}     # [EST]
BOX_DEPTH, BOX_OFF = 24.0, 5.0      # mm: depth of the box, and its distance from the fabric (cad/curtain_robot.py)
CLIP_RI, CLIP_T, CLIP_W, CLIP_ARM, WRAPPED_R = 2.95, 1.3, 12.0, 120.0, 3.05     # mm, deg: clip, and cable + fabric (same file)
MU_CLIP = 0.3               # [EST] printed clip on fabric
PETG_E, PETG_YIELD = 1700.0, 3.5    # [DS] Prusament PETG V0: MPa, % stretch at yield


def ntc_temp(r, r25=NTC_R25, b=NTC_B):
    return 1.0 / (1.0 / 298.15 + math.log(r / r25) / b) - 273.15


def roller_geometry(rod_d):
    r, c = rod_d / 2.0, ORING_CS / 2.0
    sin_t = (RING_SPACING / 2.0) / (r + c)
    theta = math.asin(sin_t)
    r_eff = R_TORUS + c * math.cos(theta)       # drive radius at the contact points
    wedge = 1.0 / math.cos(theta)               # traction gain of the two-point (V) contact
    return theta, r_eff, wedge


def motor_point(v, torque_nm):
    t_stall = T_STALL_NOM_KGCM * KGCM * v / V_NOM      # linear DC motor model [EST]
    n0 = N0_NOM_RPM * v / V_NOM
    i_stall = I_STALL_NOM_A * v / V_NOM
    i0 = I0_NOM_A * v / V_NOM
    frac = torque_nm / t_stall
    return n0 * (1 - frac), i0 + (i_stall - i0) * frac, frac, t_stall


def main():
    out = []
    p = out.append
    p("# Calculations\n")
    p("Generated by `calc/budget.py`. Do not edit by hand. `[DS]` = datasheet value, `[EST]` = estimate (not measured).\n")
    p("A later review found some of these numbers too optimistic: see \"Known issues\" in the README.\n")

    # ---- push force
    w = LOAD_KG * G
    box_kg = sum(BOX_G.values()) / 1000.0
    f_low, f_high = MU_RING_LOW * w, MU_RING_HIGH * w
    f_typ = f_high + ROBOT_DRAG_N
    f_design = f_typ * MARGIN
    p("## 1. Push force\n")
    p(f"- Load on the rings {LOAD_KG:.1f} kg = {w:.1f} N on the rod: a light curtain of up to {LOAD_KG - box_kg:.2f} kg plus the battery box with its cable, {box_kg:.2f} kg [EST].")
    p(f"- Ring friction coefficient {MU_RING_LOW}-{MU_RING_HIGH} [EST] gives {f_low:.1f}-{f_high:.1f} N to slide the rings.")
    p(f"- Robot's own rolling drag {ROBOT_DRAG_N:.1f} N [EST]. Worst case to move: **{f_typ:.1f} N**.")
    p(f"- Design push force with x{MARGIN} margin: **{f_design:.1f} N**.\n")

    # ---- traction + clamp force
    p("## 2. Traction and clamp force\n")
    p(f"Drive roller = two O-rings; the rod sits between them (two contact points). Rubber on painted steel: mu = {MU_TRACTION} [EST].")
    p("Driving tilts the swing arm, so the clamp force rises in one direction and falls in the other by")
    k_dir = CONTACT_ABOVE_PIVOT / ARM_PIVOT_TO_ROLLER
    p(f"{k_dir:.2f} x push force (contact is {CONTACT_ABOVE_PIVOT} mm above the pivot, roller {ARM_PIVOT_TO_ROLLER:.0f} mm from it).\n")
    p("| Rod | Contact angle | Drive radius | Traction gain | Spring clamp force needed |")
    p("|---|---|---|---|---|")
    geo = {}
    for d in (15, 25, 40):
        th, r_eff, wedge = roller_geometry(d)
        geo[d] = (th, r_eff, wedge)
        # worst direction: N_eff = N - k_dir*F ; need mu*wedge*N_eff >= F
        n_need = f_design / (MU_TRACTION * wedge) + k_dir * f_design
        p(f"| {d} mm | {math.degrees(th):.0f} deg | {r_eff:.1f} mm | x{wedge:.2f} | {n_need:.0f} N |")
    p("\nSpring setting: **20-28 N** at the roller covers all three (two springs, preload screws).\n")

    # ---- motor
    p("## 3. Motor operating point\n")
    p("Pololu 298:1 HPCB 6 V, fed from the cell (no boost). Linear motor model scaled from the 6 V datasheet numbers [EST].\n")
    _, r_eff, _ = geo[25]
    r_m = r_eff / 1000.0
    p("| Cell voltage | Load | Torque | % of stall | Speed | Current | Time for 1 m |")
    p("|---|---|---|---|---|---|---|")
    move_mah = None
    for v in (3.3, 3.7, 4.2):
        for label, f in (("worst case", f_typ), ("design", f_design)):
            t = f * r_m
            rpm, amps, frac, t_stall = motor_point(v, t)
            speed = 2 * math.pi * r_m * rpm / 60.0
            secs = TRAVEL_M / speed
            p(f"| {v} V | {label} {f:.1f} N | {t / KGCM:.2f} kg cm | {frac * 100:.0f} % | {speed * 1000:.0f} mm/s | {amps:.2f} A | {secs:.0f} s |")
            if v == 3.7 and label == "worst case":
                move_mah = (amps * 1000 + MOVE_MCU_MA) * secs / 3600.0
                move_secs = secs
    t_lim_force = T_LIMIT_KGCM * KGCM / r_m
    t_stall_42 = T_STALL_NOM_KGCM * 4.2 / V_NOM
    p(f"\n- Gearbox torque limit {T_LIMIT_KGCM} kg cm [DS] = {t_lim_force:.0f} N at the rod. Stall torque at 4.2 V is {t_stall_42:.1f} kg cm [EST], above that limit: firmware must stop a stall fast (it does, in 0.3 s).")
    p(f"- Stall current at 4.2 V: {I_STALL_NOM_A * 4.2 / V_NOM:.2f} A [EST]. Driver DRV8838 carrier: 1.7 A continuous [DS]. Charger battery path: 3.13 A limit [DS].")
    p("- Pololu advises 25 % of stall or less for continuous use [DS]. Here the load is higher but runs about 40 s per day.\n")

    # ---- energy
    p("## 4. Daily energy budget\n")
    sleep_ua = sum(I_SLEEP_UA.values())
    p("Sleep current:\n")
    for k, v in I_SLEEP_UA.items():
        p(f"- {k}: {v:.2f} uA")
    sleep_mah = sleep_ua * 24 / 1000.0
    p(f"- **Total {sleep_ua:.1f} uA = {sleep_mah:.2f} mAh/day**")
    led_mah = PWR_LED_MA * 24
    p(f"- Warning: the charger board's green PWR LED sits on the load rail (schematic) and would add {PWR_LED_MA:.1f} mA = **{led_mah:.0f} mAh/day** [EST]. Remove that LED.\n")
    poll_mah = POLL_S * POLL_MA / 3600.0
    motor_day = move_mah * MOVES_PER_DAY
    p(f"One hub poll: {POLL_S:.0f} s x {POLL_MA:.0f} mA = {poll_mah:.3f} mAh [EST]. One move: {move_mah:.1f} mAh ({move_secs:.0f} s, worst-case load, 3.7 V).\n")
    p("| Hub poll interval | Polls | Sleep | Motor (2 moves) | Total per day | Days on 2200 mAh, no sun | Days on 3350 mAh, no sun |")
    p("|---|---|---|---|---|---|---|")
    totals = {}
    for mins in (1, 2, 5, 15):
        polls = 24 * 60 / mins * poll_mah
        total = polls + sleep_mah + motor_day
        totals[mins] = total
        days = [c * USABLE / total for c in CELLS_MAH.values()]
        p(f"| {mins} min | {polls:.1f} mAh | {sleep_mah:.2f} mAh | {motor_day:.1f} mAh | **{total:.1f} mAh** | {days[0]:.0f} | {days[1]:.0f} |")
    p(f"\nUsable capacity taken as {USABLE * 100:.0f} % [EST]. With the PWR LED left on, add {led_mah:.0f} mAh/day to every row.\n")

    # ---- solar
    p("## 5. Solar yield\n")
    p(f"Panel 6 V 1 W, {PANEL_IMP_MA:.0f} mA at full sun [DS]. Linear charger, so charge per day = panel current x sun hours.")
    p(f"Derate {DERATE} [EST] for glass, frosting, angle and shading. Charger's own draw while lit: {CHARGER_IQ_IN_MA} mA x {SUN_HOURS_CHARGER_ON:.0f} h.")
    p("Sun hours: PVGIS-SARAH2, vertical plane, one example site, rounded [DS]. Use the values for your own site.\n")
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    need = totals[5]
    p(f"Need at 5 min polling: {need:.1f} mAh/day.\n")
    p("| Window faces | Worst month | Sun on glass | Charge per day | Margin vs need | Best month charge |")
    p("|---|---|---|---|---|---|")
    overhead = CHARGER_IQ_IN_MA * SUN_HOURS_CHARGER_ON
    for face, h in PVGIS.items():
        q = [max(0.0, PANEL_IMP_MA * x * DERATE - overhead) for x in h]
        i = min(range(12), key=lambda k: q[k])
        j = max(range(12), key=lambda k: q[k])
        p(f"| {face} | {months[i]} | {h[i]:.1f} kWh/m2/day | {q[i]:.0f} mAh | x{q[i] / need:.1f} | {q[j]:.0f} mAh ({months[j]}) |")
    p("\nNorth-facing or heavily shaded windows do not cover a 5 min poll in winter: poll slower, or charge by USB now and then.\n")

    # ---- charge temperature
    p("## 6. Charging temperature\n")
    r_hot = V_HOT / (I_TS_UA * 1e-6)
    r_cold = V_COLD / (I_TS_UA * 1e-6)
    t_hot, t_cold = ntc_temp(r_hot), ntc_temp(r_cold)
    p(f"- Cell limit while charging: {CELL_CHARGE_C[0]} to {CELL_CHARGE_C[1]} C [DS].")
    p(f"- bq25185 with its standard 10 k / B3435 NTC: bias {I_TS_UA:.0f} uA, trips at {V_HOT} V and {V_COLD} V [DS]")
    p(f"  = {r_hot / 1000:.2f} k and {r_cold / 1000:.1f} k = charging stops above **{t_hot:.0f} C** and below **{t_cold:.0f} C** (calculated).")
    p(f"- Gap: hardware allows charging between {CELL_CHARGE_C[1]} and {t_hot:.0f} C. Firmware closes it: every 5 min or less it reads the same NTC on the cell and pulls the charger's /CE pin high at {CELL_CHARGE_C[1]} C and above. Not tested on hardware; the chip's reading error is worth about +-2 C here [EST].")
    t_button = ntc_temp(V_BUTTON / (I_TS_UA * 1e-6))
    r25, b, rs = 6800.0, 4200.0, 220.0
    t_swap = 1.0 / (1.0 / 298.15 + math.log((V_BUTTON / (I_TS_UA * 1e-6) - rs) / r25) / b) - 273.15
    p(f"- An NTC that makes the charger itself stop at 45 C (6.8 k / B4200 plus {rs:.0f} ohm) is no longer planned: from {t_swap:.0f} C its voltage is below {V_BUTTON * 1000:.0f} mV, which the charger takes for a pressed off-button [DS]. The standard NTC gets there at {t_button:.0f} C.\n")

    # ---- battery box
    p("## 7. Battery box and cable\n")
    p("Only the cell has the 45 C limit, so only the cell leaves the robot: it hangs in a box on the room side of the curtain, in its shade.\n")
    r_extra = 2 * CABLE_MAX_M * R_CORE + 2 * R_PLUG + R_FUSE
    p(f"Loss, there and back, with {CABLE_MAX_M:.0f} m of cable: two 0.5 mm2 cores {2000 * CABLE_MAX_M * R_CORE:.0f} mohm [DS], plug {2000 * R_PLUG:.1f} mohm [DS], fuse {1000 * R_FUSE:.1f} mohm [DS] = **{1000 * r_extra:.0f} mohm**.\n")
    _, i_move, _, _ = motor_point(3.7, f_typ * r_m)
    p("| When | Current | Voltage lost |")
    p("|---|---|---|")
    for what, amps in (("Moving, worst-case load", i_move), ("Stalled, full cell", I_STALL_NOM_A * 4.2 / V_NOM), ("Charging in full sun", PANEL_IMP_MA / 1000)):
        p(f"| {what} | {amps:.2f} A | {amps * r_extra * 1000:.0f} mV |")
    def sag(v, r):
        return v - (I_STALL_NOM_A * v / V_NOM + MOVE_MCU_MA / 1000) * (R_CELL + r)
    p(f"\n- Lowest voltage at which the firmware still moves: {V_LIMIT} V instead of {V_LIMIT_V1} V. A stall then pulls the charger's battery pin down to {sag(V_LIMIT, r_extra):.2f} V, as before the cable ({sag(V_LIMIT_V1, 0):.2f} V) [EST]. The firmware stops at 3.10 V, the charger cuts off at 3.0 V [DS].")
    r45 = NTC_R25 * math.exp(NTC_B * (1 / 318.15 - 1 / 298.15))
    slope = I_TS_UA * 1e-6 * r45 * NTC_B / 318.15 ** 2
    p(f"- The NTC has two thin wires of its own. On the battery's minus wire the charging current would make it read {PANEL_IMP_MA / 1000 * CABLE_MAX_M * R_CORE / slope:.0f} C too cold at 45 C. Its own wires add {2 * CABLE_MAX_M * R_NTC_CORE:.1f} ohm to {r45 / 1000:.1f} kohm: nothing.")
    p("- Fuse 3 A: carries 3 A for at least 4 h, opens within 0.3 s at 8.25 A [DS]. It protects the cable, the cell's own circuit protects the cell.")
    p(f"- Weight: {', '.join(f'{k} {v} g' for k, v in BOX_G.items())} = **{sum(BOX_G.values())} g** [EST].")
    # heat balance per area: back (fabric across an air gap), two sides (warm air rising along the curtain), front (room)
    def box_c(room, fabric):
        h_back, h_free = 9.5, 9.0       # W/m2K, radiation + air [EST]
        return (h_back * fabric + 2 * h_free * (room + 5) + h_free * room) / (h_back + 3 * h_free)
    p(f"- Temperature [EST]: with 27 C in the room and the sunlit curtain at 45 C the box settles at about **{box_c(27, 45):.0f} C**; with 35 C and 55 C at about {box_c(35, 55):.0f} C. The NTC and the 45 C stop stay for days that are worse.")
    p(f"- Shade: the box stands out {BOX_DEPTH + BOX_OFF:.0f} mm from the fabric. {(BOX_DEPTH + BOX_OFF) * math.tan(math.radians(60)):.0f} mm behind the curtain's edge the sun misses it up to 60 degrees from the side.")
    ends_at = SPARE_M - BELOW_ROD_M - BELOW_CABLE_M
    assert ends_at >= FLOOR_M
    p(f"- Length: at most the rod's height above the floor minus {SPARE_M} m, and never more than {CABLE_MAX_M:.0f} m. The plug and the box add {BELOW_CABLE_M * 1000:.0f} mm below the cable, so the box ends {ends_at:.2f} m or more above the floor.")
    # clip: each arm is a curved beam, fixed at the back, pushed open at its end
    rm, arm = CLIP_RI + CLIP_T / 2, math.radians(CLIP_ARM)
    n = 2000
    integral = sum((math.cos((k + 0.5) * arm / n) - math.cos(arm)) ** 2 for k in range(n)) * arm / n
    open_mm = WRAPPED_R + CLIP_T / 2 - rm * math.sin(math.pi - arm)
    force = open_mm * PETG_E * CLIP_W * CLIP_T ** 3 / 12 / (rm ** 3 * integral)
    strain = (1 - math.cos(arm)) * force * rm * CLIP_T / 2 / (PETG_E * CLIP_W * CLIP_T ** 3 / 12) * 100
    # pushing it on: the round ends of the arms slide over the cable; phi = angle between the push and the contact
    push = 0.0
    for tenth in range(300, 901):
        phi = math.radians(tenth / 10)
        arm_n = max(0.0, (WRAPPED_R + CLIP_T / 2) * math.sin(phi) - rm * math.sin(math.pi - arm)) * force / open_mm
        push = max(push, 2 * arm_n * (1 / math.tan(phi) + MU_CLIP))
    p(f"- Clip: each arm opens {open_mm:.1f} mm to pass over cable and fabric. That stretches it {strain:.1f} % (PETG V0 yields at {PETG_YIELD} % [DS]). Pushing it on or pulling it off takes about {push:.0f} N [EST].\n")
    print("\n".join(out))


if __name__ == "__main__":
    main()
