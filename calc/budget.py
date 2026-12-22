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
    "bq25185 input: the box feeds its own USB-C socket, which is also the charger's input [DS]": 30.0,
    "MAX40200 in the box, passing current [DS]": 7.0,
    "MAX40200 in the robot, blocking (1.2 + 0.55) [DS]": 1.75,
    "voltage divider 2 x 2.2 Mohm at 3.7 V": 3.7 / 4.4,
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
I_TS_RANGE, V_HOT_RANGE = (36.5, 39.5), (0.105, 0.125)   # [DS] min, max
NTC_R25, NTC_TOL = 6800.0, 0.03     # [DS] Vishay NTCLE100E3682HB0: 6.8 k, 3 %
NTC_ABCD = (-14.6337, 4791.842, -115334.0, -3.730535e6)     # [DS] its curve: R/R25 = exp(A + B/T + C/T2 + D/T3)
STD_R25, STD_B = 10_000.0, 3435.0   # [DS] the NTC the chip is built for
CELL_CHARGE_C = (0, 45)     # [DS] Samsung INR18650-35E: charge 0 to 45 C (typical Li-ion limit)
V_BUTTON = 0.090            # [DS] below this the charger takes the pin for a pressed off-button

# USB-C link: panel -> 5 V regulator -> one-way switch -> cable -> charger in the battery box; back: charger -> one-way switch -> cable -> robot
V_REG, V_REG_DROP = 5.0, 0.33       # [DS] MCP1702-5002E: output, and what it needs on top at 250 mA (typ)
V_USB_MAX = 5.5                     # [DS] XIAO's 3.3 V converter (SGM6029) and USB itself
R_SWITCH, V_SWITCH0 = 0.17, 0.012   # MAX40200 in SOT-23: 32 mV at 0.1 A, 97 mV at 0.5 A [DS] = 12 mV + 0.17 ohm
V_DIODE = 0.35                      # [EST] MBRX120 Schottky between the charger board's USB-C socket and its chip
V_INDPM = 0.33                      # [DS] the charger needs its input this far above the cell
R_CABLE = 0.15                      # [DS] USB-C rule: at most 0.75 V lost there and back at the rated current. 5 A cable, worst case
R_FUSE = 0.0295                     # [DS] Littelfuse PICO II, 3 A, cold
R_BATFET = 0.115                    # [DS] bq25185 between battery and load output
R_CELL = 0.11                       # [EST] cell, its protection circuit and leads
V_LIMIT, V_ABORT, V_ESP_MIN = 3.55, 3.05, 3.0   # firmware: no move below this resting cell voltage; stops below this supply; controller's minimum [DS]
V_CRUISE = 3.6                      # firmware: motor voltage

# battery box: hangs on the cable on the room side of the curtain
CABLES_M = (0.5, 1.0, 1.5)          # USB-C cables are sold in these lengths
CABLE_MAX_M = 1.0
FLOOR_M, SPARE_M = 1.6, 1.75        # the box must end this high above the floor; cable length = height of the rod minus SPARE_M
OVER_HEM_M, BOX_H_M, BELOW_ROD_M = 0.040, 0.111, 0.030   # cable used between the wall socket and the fabric; box; socket under the rod's axis
PULL_USB_N = 6.0                    # [DS] USB-C plugs must hold at least this, also after 10 000 cycles
BOX_G = {"cell": 48, "printed box and cap": 49, "charger board": 7, "1 m of cable": 30, "fuse, screws, 8 clips": 8}     # [EST]
BOX_W, BOX_DEPTH, BOX_H, BOX_OFF = 38.0, 24.0, 110.6, 4.5   # mm: the box, and its distance from the fabric (cad/curtain_robot.py)
CLIP_RI, CLIP_T, CLIP_W, CLIP_ARM, WRAPPED_R = 2.30, 1.1, 12.0, 120.0, 2.40     # mm, deg: clip, and cable + fabric (same file)
MU_CLIP = 0.3               # [EST] printed clip on fabric
PETG_E, PETG_YIELD = 1700.0, 3.5    # [DS] Prusament PETG V0: MPa, % stretch at yield


def ntc_temp(r, r25=NTC_R25):
    """Temperature at which the NTC has r ohm (its curve falls all the way)."""
    a, b, c, d = NTC_ABCD
    lo, hi = -40.0, 125.0
    while hi - lo > 1e-4:
        t = (lo + hi) / 2
        k = t + 273.15
        lo, hi = (t, hi) if r25 * math.exp(a + b / k + c / k ** 2 + d / k ** 3) > r else (lo, t)
    return lo


def rail(cell, load):
    """Supply at the robot when the motor's current is load(supply): back through fuse, charger, one-way switch and cable."""
    r_chain = R_CELL + R_FUSE + R_BATFET + R_SWITCH + R_CABLE
    v = cell
    for _ in range(60):
        v = cell - V_SWITCH0 - (load(v) + MOVE_MCU_MA / 1000) * r_chain
    return v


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
    p(f"Pololu 298:1 HPCB 6 V, fed from the cell through the USB-C cable (no boost), at most {V_CRUISE} V on the motor. Linear motor model scaled from the 6 V datasheet numbers [EST].\n")
    _, r_eff, _ = geo[25]
    r_m = r_eff / 1000.0
    p("| Cell voltage | Load | Supply at the robot | Torque | % of stall | Speed | Current | Time for 1 m |")
    p("|---|---|---|---|---|---|---|---|")
    move_mah = None
    rails = {}
    for v in (V_LIMIT, 3.7, 4.2):
        for label, f in (("worst case", f_typ), ("design", f_design)):
            t = f * r_m
            supply = rail(v, lambda u: motor_point(min(u, V_CRUISE), t)[1])
            rails[v, label] = supply
            rpm, amps, frac, t_stall = motor_point(min(supply, V_CRUISE), t)
            speed = 2 * math.pi * r_m * rpm / 60.0
            secs = TRAVEL_M / speed
            p(f"| {v} V | {label} {f:.1f} N | {supply:.2f} V | {t / KGCM:.2f} kg cm | {frac * 100:.0f} % | {speed * 1000:.0f} mm/s | {amps:.2f} A | {secs:.0f} s |")
            if v == 3.7 and label == "worst case":
                move_mah = (amps * 1000 + MOVE_MCU_MA) * secs / 3600.0
                move_secs = secs
    t_lim_force = T_LIMIT_KGCM * KGCM / r_m
    t_stall_max = T_STALL_NOM_KGCM * V_CRUISE / V_NOM
    p(f"\n- Gearbox torque limit {T_LIMIT_KGCM} kg cm [DS] = {t_lim_force:.0f} N at the rod. Stall torque at {V_CRUISE} V is {t_stall_max:.1f} kg cm [EST], just above that limit: the firmware stops a stall in 0.3 s.")
    p(f"- Stall current at {V_CRUISE} V: {I_STALL_NOM_A * V_CRUISE / V_NOM:.2f} A [EST]. One-way switch MAX40200: 1.0 A continuous [DS]. Driver DRV8838 carrier: 1.7 A continuous [DS]. Charger battery path: 3.13 A limit [DS].")
    p("- Pololu advises 25 % of stall or less for continuous use [DS]. Here the load is higher but runs under a minute per day.\n")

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
    p("\nNorth-facing or heavily shaded windows do not cover a 5 min poll in winter: poll slower, or charge the box by USB now and then.\n")

    # ---- charge temperature
    p("## 6. Charging temperature\n")
    r_hot = V_HOT / (I_TS_UA * 1e-6)
    r_cold = V_COLD / (I_TS_UA * 1e-6)
    t_hot, t_cold = ntc_temp(r_hot), ntc_temp(r_cold)
    t_low = ntc_temp(V_HOT_RANGE[1] / (I_TS_RANGE[0] * 1e-6), NTC_R25 * (1 - NTC_TOL))
    t_high = ntc_temp(V_HOT_RANGE[0] / (I_TS_RANGE[1] * 1e-6), NTC_R25 * (1 + NTC_TOL))
    t_std = 1.0 / (1.0 / 298.15 + math.log(r_hot / STD_R25) / STD_B) - 273.15
    p(f"- Cell limit while charging: {CELL_CHARGE_C[0]} to {CELL_CHARGE_C[1]} C [DS].")
    p(f"- The charger itself stops charging, with no firmware in between. It feeds the NTC {I_TS_UA:.0f} uA and stops at {V_HOT} V and {V_COLD} V [DS] = {r_hot / 1000:.2f} k and {r_cold / 1000:.1f} k.")
    p(f"- With the 10 k / B3435 NTC it is made for, that would be {t_std:.0f} C: too hot for the cell. With a **6.8 k / B3977 NTC** it is **{t_hot:.0f} C** and {t_cold:.0f} C (calculated).")
    p(f"- Worst case of all tolerances together: it stops somewhere between {t_low:.0f} and {t_high:.0f} C.")
    p(f"- A broken NTC wire reads as very cold: charging stops. A shorted one, or a cell above about {ntc_temp(V_BUTTON / (I_TS_UA * 1e-6)):.0f} C, reads below {V_BUTTON * 1000:.0f} mV, which the charger takes for a pressed off-button [DS]: when the sun goes, the box switches off until the next sun or USB charger.")
    p("- Not covered: an NTC that comes off the cell.\n")

    # ---- battery box
    p("## 7. Battery box and USB-C cable\n")
    p("The box holds the cell, the charger, the fuse and the NTC, and has one USB-C socket. The cable carries only plus and minus, so an ordinary USB-C cable fits, and whatever is plugged into the box meets a charger and never the bare cell.\n")
    p("**In the sun** the robot feeds the cable:\n")
    i_sun = PANEL_IMP_MA / 1000
    v_link = V_REG - V_SWITCH0 - i_sun * R_SWITCH
    v_in = v_link - i_sun * R_CABLE - V_DIODE
    assert V_REG * 1.03 < V_USB_MAX and v_in > 4.2 + V_INDPM
    p(f"- Regulator {V_REG:.1f} V [DS], one-way switch {1000 * (V_REG - v_link):.0f} mV, cable {1000 * i_sun * R_CABLE:.0f} mV, input diode of the charger board {V_DIODE} V [EST]: **{v_in:.2f} V** at the charger. A full cell needs {4.2 + V_INDPM:.2f} V [DS]: enough.")
    p(f"- The panel must reach {V_REG + V_REG_DROP:.1f} V for that. With less sun the charger pulls everything down to {V_INDPM} V above the cell [DS]: at 3.7 V in the cell the panel works at about {3.7 + V_INDPM + V_DIODE + i_sun * R_CABLE + (V_REG - v_link) + V_REG_DROP:.1f} V.")
    p(f"- Never more than {V_REG * 1.03:.2f} V on the cable (regulator +3 % [DS]): below the {V_USB_MAX} V of USB and of the controller's converter. The bare panel would give up to about 7 V.\n")
    p("**Without sun** the box feeds the cable:\n")
    p("| Part of the way | Resistance |")
    p("|---|---|")
    chain = {"Cell, its protection circuit, leads [EST]": R_CELL, "Fuse [DS]": R_FUSE, "Charger, battery to load [DS]": R_BATFET, "One-way switch [DS]": R_SWITCH, "USB-C cable for 5 A, there and back, worst case allowed [DS]": R_CABLE}
    for k, v in chain.items():
        p(f"| {k} | {1000 * v:.0f} mohm |")
    p(f"| **Together** | **{1000 * sum(chain.values()):.0f} mohm**, plus {1000 * V_SWITCH0:.0f} mV |")
    stall = rail(V_LIMIT, lambda u: I_STALL_NOM_A * min(u, V_CRUISE) / V_NOM)
    assert stall > V_ESP_MIN and rails[V_LIMIT, "design"] > V_ABORT
    p(f"\n- Lowest cell voltage at which the firmware still moves: **{V_LIMIT} V**. The robot then gets {rails[V_LIMIT, 'worst case']:.2f} V while moving and {stall:.2f} V in a stall [EST]. The controller needs {V_ESP_MIN:.1f} V [DS], and the firmware stops a move at {V_ABORT} V.")
    p(f"- A cable for 3 A may lose 0.75 V at 3 A = 250 mohm [DS]: {(0.25 - R_CABLE) * 0.8 * 1000:.0f} mV more at 0.8 A. Take one marked 5 A or 100 W.")
    p("- Why a one-way switch in the box: without it the 5 V from the robot would reach the cell past the charger. It blocks from the first microamps on: 1.2 uA at 0.1 V the wrong way [DS]. An ideal diode such as the LM66100 blocks only above about 0.5 A [DS], more than the panel gives.")
    p("- Fuse 3 A: opens within 0.3 s at 8.25 A [DS]. It is for a short on the charger board. A short on the cable meets the charger's own 3.13 A limit [DS] first.")
    p(f"- Weight: {', '.join(f'{k} {v} g' for k, v in BOX_G.items())} = **{sum(BOX_G.values())} g** [EST].")
    # heat balance per area: back (fabric across an air gap), two sides (warm air rising along the curtain), front (room)
    watts = i_sun * (v_in + V_DIODE - 3.7)      # what the charger turns into heat in full sun
    def box_c(room, fabric):
        h_back, h_free = 9.5, 9.0       # W/m2K, radiation + air [EST]
        back, front, sides = h_back * BOX_W, h_free * BOX_W, 2 * h_free * BOX_DEPTH
        return (back * fabric + sides * (room + 5) + front * room + watts / BOX_H * 1e6) / (back + front + sides)
    p(f"- Temperature [EST]: with 27 C in the room and the sunlit curtain at 45 C the box settles at about **{box_c(27, 45):.0f} C**; with 35 C and 55 C at about {box_c(35, 55):.0f} C. That includes {watts:.1f} W from the charger in full sun. On worse days the charger stops charging by itself (section 6).")
    p(f"- Shade: the box stands out {BOX_DEPTH + BOX_OFF:.0f} mm from the fabric. {(BOX_DEPTH + BOX_OFF) * math.tan(math.radians(60)):.0f} mm behind the curtain's edge the sun misses it up to 60 degrees from the side.")
    p(f"- Holding: a USB-C plug must hold {PULL_USB_N:.0f} N even when worn [DS]. Box and contents weigh {(sum(BOX_G.values()) - BOX_G['1 m of cable']) / 1000 * G:.1f} N. Two clips on the box carry it too.")
    ends_at = SPARE_M + OVER_HEM_M - BELOW_ROD_M - BOX_H_M
    assert ends_at >= FLOOR_M and CABLE_MAX_M == 1.0
    p(f"- Length: at most the rod's height above the floor minus {SPARE_M} m, and never more than {CABLE_MAX_M:.0f} m. The box then ends {ends_at:.2f} m or more above the floor. Ready cables: " + ", ".join(f"{c} m for a rod at {c + SPARE_M:.2f} m or higher" for c in CABLES_M if c <= CABLE_MAX_M) + ".")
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
