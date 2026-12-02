#!/usr/bin/env python3
"""Corrige la duree d'une activite FIT de musculation (Garmin) pour Garmin/Strava.

Usage :
  python3 fit_fix_duration.py in.fit --inspect
  python3 fit_fix_duration.py in.fit out.fit [--rest-index N] [--rest-seconds S]

- --rest-index N   : message_index de la serie de repos a modifier (defaut : la derniere serie de repos)
- --rest-seconds S : nouvelle duree de ce repos en secondes (si omis : aucune serie modifiee)
- --set-index N --set-seconds S : nouvelle duree d'une serie quelconque, active ou repos
  (defaut : la derniere serie). Pour un fichier a une seule serie (seance non decoupee).
Ensuite, dans tous les cas :
- duree totale (session.total_elapsed_time, session.total_timer_time, activity.total_timer_time)
  = somme des durees de toutes les series (actives + repos)
- suppression des messages 'record' (n 20) horodates apres debut + total (arrondi sup.)
- evenements timer stop/stop_all et device_info posterieurs ramenes a l'heure de fin
- en-tete (taille des donnees + CRC d'en-tete) et CRC de fichier recalcules
Tout le reste est recopie octet pour octet.
"""
import sys, struct, math, argparse


def crc16(data, crc=0):
    t = [0x0000, 0xCC01, 0xD801, 0x1400, 0xF001, 0x3C00, 0x2800, 0xE401,
         0xA001, 0x6C00, 0x7800, 0xB401, 0x5000, 0x9C01, 0x8801, 0x4400]
    for b in data:
        tmp = t[crc & 0xF]; crc = (crc >> 4) & 0x0FFF; crc = crc ^ tmp ^ t[b & 0xF]
        tmp = t[crc & 0xF]; crc = (crc >> 4) & 0x0FFF; crc = crc ^ tmp ^ t[(b >> 4) & 0xF]
    return crc


def parse(b):
    """Renvoie (hs, liste de messages). Message = dict(start, end, is_def, gnum, endian, offs, ts)."""
    hs = b[0]
    ds = struct.unpack('<I', b[4:8])[0]
    end = hs + ds
    if b[8:12] != b'.FIT' or len(b) < end + 2:
        sys.exit('Fichier FIT invalide ou tronque')
    defs, msgs, p, last_ts = {}, [], hs, None
    while p < end:
        m0 = p; h = b[p]; p += 1
        if h & 0x80:  # en-tete a horodatage compresse
            local, is_def, dev = (h >> 5) & 3, False, False
            off = h & 0x1F
            ts_c = (last_ts & ~0x1F) + off + (0x20 if off < (last_ts & 0x1F) else 0)
        else:
            local, is_def, dev, ts_c = h & 0x0F, bool(h & 0x40), bool(h & 0x20), None
        if is_def:
            endian = '>' if b[p + 1] else '<'
            gnum = struct.unpack(endian + 'H', b[p + 2:p + 4])[0]
            nf = b[p + 4]; p += 5
            fields = [(b[p + 3 * i], b[p + 3 * i + 1]) for i in range(nf)]; p += 3 * nf
            devsize = 0
            if dev:
                nd = b[p]; p += 1
                for _ in range(nd):
                    devsize += b[p + 1]; p += 3
            defs[local] = (gnum, endian, fields, devsize)
            msgs.append(dict(start=m0, end=p, is_def=True))
            continue
        gnum, endian, fields, devsize = defs[local]
        offs, q = {}, p
        for fnum, size in fields:
            offs[fnum] = (q, size); q += size
        q += devsize
        ts = ts_c
        if 253 in offs:
            ts = struct.unpack(endian + 'I', b[offs[253][0]:offs[253][0] + 4])[0]
        if ts is not None:
            last_ts = ts
        msgs.append(dict(start=m0, end=q, is_def=False, gnum=gnum, endian=endian, offs=offs, ts=ts))
        p = q
    if p != end:
        sys.exit('Erreur de parsing : fin des donnees incoherente')
    return hs, msgs


def rd(b, m, f, fmt='I'):
    if f not in m['offs']:
        return None
    o, s = m['offs'][f]
    n = struct.calcsize(fmt)
    if s < n:
        return None
    return struct.unpack(m['endian'] + fmt, b[o:o + n])[0]


def wr(buf, m, f, v, fmt='I'):
    o, s = m['offs'][f]
    buf[o:o + struct.calcsize(fmt)] = struct.pack(m['endian'] + fmt, v)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('dst', nargs='?')
    ap.add_argument('--inspect', action='store_true')
    ap.add_argument('--rest-index', type=int)
    ap.add_argument('--rest-seconds', type=float)
    ap.add_argument('--set-index', type=int)
    ap.add_argument('--set-seconds', type=float)
    a = ap.parse_args()
    if a.set_seconds is not None and a.rest_seconds is not None:
        sys.exit('--rest-seconds et --set-seconds sont exclusifs')
    b = bytearray(open(a.src, 'rb').read())
    hs, msgs = parse(b)
    sets = [m for m in msgs if not m['is_def'] and m['gnum'] == 225]
    sess = [m for m in msgs if not m['is_def'] and m['gnum'] == 18]
    if not sess:
        sys.exit('Pas de message session')
    if len(sess) > 1:
        sys.exit('Plusieurs sessions : non gere')
    start = rd(b, sess[0], 2)
    INV = 0xFFFFFFFF

    def show(title):
        print(title)
        tot = 0
        for m in sets:
            d = rd(b, m, 0)
            st = b[m['offs'][5][0]] if 5 in m['offs'] else None
            idx = rd(b, m, 10, 'H'); reps = rd(b, m, 3, 'H')
            kind = {0: 'repos', 1: 'active'}.get(st, st)
            dd = 0 if d in (None, INV) else d
            tot += dd
            print(f"  set #{idx:>2} {kind:<6} {dd/1000:>10.3f} s  ({int(dd/1000//60)}:{dd/1000%60:06.3f})"
                  + (f"  reps={reps}" if reps not in (None, 0xFFFF) else ''))
        print(f"  somme des series : {tot/1000:.3f} s ({int(tot/1000//60)}:{tot/1000%60:06.3f})")
        print(f"  session.total_timer_time   : {rd(b, sess[0], 8)/1000:.3f} s")
        print(f"  session.total_elapsed_time : {rd(b, sess[0], 7)/1000:.3f} s")
        recs = [m['ts'] for m in msgs if not m['is_def'] and m['gnum'] == 20 and m['ts'] is not None]
        if recs:
            print(f"  records : {len(recs)}, etendue {max(recs) - min(recs)} s")
        return tot

    if a.inspect or not a.dst:
        show('ETAT DU FICHIER'); return

    # 1) modifier le repos cible
    if a.rest_seconds is not None:
        rests = [m for m in sets if 5 in m['offs'] and b[m['offs'][5][0]] == 0]
        if a.rest_index is not None:
            rests = [m for m in rests if rd(b, m, 10, 'H') == a.rest_index]
        else:
            rests = rests[-1:]
        if len(rests) != 1:
            sys.exit('Serie de repos introuvable')
        old = rd(b, rests[0], 0)
        wr(b, rests[0], 0, round(a.rest_seconds * 1000))
        print(f"repos #{rd(b, rests[0], 10, 'H')} : {old/1000:.3f} s -> {a.rest_seconds:.3f} s")

    if a.set_seconds is not None:
        tgt = [m for m in sets if a.set_index is None or rd(b, m, 10, 'H') == a.set_index]
        tgt = tgt[-1:] if a.set_index is None else tgt
        if len(tgt) != 1:
            sys.exit('Serie introuvable')
        old = rd(b, tgt[0], 0)
        wr(b, tgt[0], 0, round(a.set_seconds * 1000))
        print(f"serie #{rd(b, tgt[0], 10, 'H')} : {old/1000:.3f} s -> {a.set_seconds:.3f} s")

    # 2) total = somme des series
    total_ms = sum(rd(b, m, 0) for m in sets if rd(b, m, 0) not in (None, INV))
    for m in sess:
        for f in (7, 8):
            if f in m['offs']:
                wr(b, m, f, total_ms)
    for m in msgs:
        if not m['is_def'] and m['gnum'] == 34 and 0 in m['offs']:
            wr(b, m, 0, total_ms)
    cutoff = start + math.ceil(total_ms / 1000)

    # 3) reconstruire le flux : couper les records apres la fin, recaler stop + device_info
    out = bytearray(); dropped = moved = 0
    for m in msgs:
        chunk = bytearray(b[m['start']:m['end']])
        if not m['is_def']:
            g, ts = m['gnum'], m['ts']
            if g == 20 and ts is not None and ts > cutoff:
                dropped += 1; continue
            late = ts is not None and ts > cutoff and 253 in m['offs']
            if late and (g == 23 or (g == 21 and b[m['offs'][0][0]] == 0 and b[m['offs'][1][0]] in (4, 9))):
                o = m['offs'][253][0] - m['start']
                chunk[o:o + 4] = struct.pack(m['endian'] + 'I', cutoff); moved += 1
        out += chunk
    hdr = bytearray(b[:hs]); hdr[4:8] = struct.pack('<I', len(out))
    if hs == 14:
        hdr[12:14] = struct.pack('<H', crc16(hdr[:12]))
    res = hdr + out
    res += struct.pack('<H', crc16(res))
    open(a.dst, 'wb').write(res)
    print(f"total -> {total_ms/1000:.3f} s ; records supprimes : {dropped} ; horodatages recales : {moved}")
    b = bytearray(res); hs, msgs = parse(b)
    sets = [m for m in msgs if not m['is_def'] and m['gnum'] == 225]
    sess = [m for m in msgs if not m['is_def'] and m['gnum'] == 18]
    show('RESULTAT')
    assert crc16(res[:-2]) == struct.unpack('<H', res[-2:])[0]


if __name__ == '__main__':
    main()
