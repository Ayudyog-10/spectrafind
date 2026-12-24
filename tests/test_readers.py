"""Spectral file readers: every format on a file written to its published layout, plus combining and resampling."""

import io
import os
import struct
import tempfile
import unittest
import zipfile

import numpy as np
import pandas as pd

from core import readers as rd

AX = np.linspace(1000, 1700, 141)                      # nm
def spec(k=0):
    return 0.3 + 0.1 * np.exp(-((AX - 1200 - 50 * k) / 40) ** 2)


class TableTest(unittest.TestCase):
    def test_wide_csv_with_metadata(self):
        d = tempfile.mkdtemp()
        df = pd.DataFrame([spec(k) for k in range(5)], columns=[f"{a:g}" for a in AX])
        df.insert(0, "Moisture", [1.0, 2, 3, 4, 5])
        df.insert(0, "Sample", list("ABCDE"))
        df.to_csv(os.path.join(d, "w.csv"), index=False)
        s = rd.read(os.path.join(d, "w.csv"))
        self.assertEqual(s.X.shape, (5, 141))
        self.assertEqual(s.names, list("ABCDE"))
        self.assertEqual(s.unit, "nm")
        self.assertEqual(list(s.meta["Moisture"]), [1, 2, 3, 4, 5])
        np.testing.assert_allclose(s.X[2], spec(2))

    def test_transposed_semicolon_decimal_comma(self):
        d = tempfile.mkdtemp()
        lines = ["nm;S1;S2"] + [f"{a:g};{str(round(y1, 6)).replace('.', ',')};{str(round(y2, 6)).replace('.', ',')}"
                                for a, y1, y2 in zip(AX, spec(0), spec(1))]
        open(os.path.join(d, "t.txt"), "w").write("\n".join(lines))
        s = rd.read(os.path.join(d, "t.txt"))
        self.assertEqual(s.X.shape, (2, 141))
        self.assertEqual(s.names, ["S1", "S2"])
        np.testing.assert_allclose(s.X[1], spec(1), atol=1e-6)

    def test_excel_and_headers_with_units(self):
        d = tempfile.mkdtemp()
        df = pd.DataFrame([spec(0)], columns=[f"{a:g} nm" for a in AX])
        df.insert(0, "ID", ["X1"])
        df.to_excel(os.path.join(d, "e.xlsx"), index=False)
        s = rd.read(os.path.join(d, "e.xlsx"))
        np.testing.assert_allclose(s.axis, AX)
        self.assertEqual(s.names, ["X1"])


class JcampTest(unittest.TestCase):
    def test_asdf_difdup_and_sqz(self):
        self.assertEqual(rd._asdf_line("100 1JT%jX")[0], [100, 1, 2, 3, 3, 2, 1, 0, -1, -2, -3])
        self.assertEqual(rd._asdf_line("100 1BCCBA@abc")[0], [100, 1, 2, 3, 3, 2, 1, 0, -1, -2, -3])
        self.assertEqual(rd._asdf_line("1.5 10 -20 3.25")[0], [1.5, 10, -20, 3.25])

    def test_file_affn_and_compressed(self):
        y = np.round(spec(0) * 10000).astype(int)
        lines = ["##TITLE=tab A", "##JCAMP-DX=4.24", "##XUNITS=NANOMETERS", "##YUNITS=ABSORBANCE", "##YFACTOR=0.0001",
                 f"##FIRSTX={AX[0]}", f"##LASTX={AX[-1]}", f"##NPOINTS={len(AX)}", "##XYDATA=(X++(Y..Y))"]
        for i in range(0, len(y), 10):
            lines.append(f"{AX[i]:g} " + " ".join(str(v) for v in y[i:i + 10]))
        lines.append("##END=")
        s = rd.read_jcamp("\n".join(lines), "a.jdx")
        np.testing.assert_allclose(s.X[0], y * 1e-4)
        self.assertEqual(s.unit, "nm")
        # same data, DIF compressed with Y-check values
        def dif(vals):
            out = [str(vals[0])]
            for a, b in zip(vals[:-1], vals[1:]):
                d = b - a
                ch = "%" if d == 0 else ("JKLMNOPQR"[int(str(abs(d))[0]) - 1] if d > 0 else "jklmnopqr"[int(str(abs(d))[0]) - 1])
                out.append(ch + str(abs(d))[1:])
            return "".join(out)
        comp = lines[:8] + ["##XYDATA=(X++(Y..Y))"]
        i = 0
        while i < len(y):
            chunk = list(y[i:i + 10])
            if i > 0:
                chunk = [y[i - 1]] + chunk           # Y check value
            comp.append(f"{AX[max(i - 1, 0) if i else 0]:g} {dif([int(v) for v in chunk])}")
            i += 10
        comp.append("##END=")
        s2 = rd.read_jcamp("\n".join(comp), "b.jdx")
        np.testing.assert_allclose(s2.X[0], y * 1e-4)


def spc_bytes(ys, x0, x1, float_y=True, multi=False):
    n = len(ys[0])
    flags = 0x04 if multi else 0
    hdr = bytearray(512)
    struct.pack_into("<BBbi", hdr, 0, flags, 0x4B, 0, -128 if float_y else 0)
    struct.pack_into("<b", hdr, 3, -128 if float_y else 8)
    struct.pack_into("<i", hdr, 4, n)
    struct.pack_into("<dd", hdr, 8, x0, x1)
    struct.pack_into("<i", hdr, 24, len(ys))
    hdr[28] = 3
    out = bytes(hdr)
    for y in ys:
        sub = bytearray(32)
        struct.pack_into("<b", sub, 1, -128 if float_y else 8)
        out += bytes(sub)
        out += (np.asarray(y, "<f4").tobytes() if float_y else np.round(np.asarray(y) * 2 ** 24).astype("<i4").tobytes())
    return out


class BinaryTest(unittest.TestCase):
    def test_spc_float_int_multi(self):
        s = rd.read_spc(spc_bytes([spec(0)], AX[0], AX[-1]), "a.spc")
        np.testing.assert_allclose(s.X[0], spec(0), rtol=1e-6)
        np.testing.assert_allclose(s.axis, AX)
        self.assertEqual(s.unit, "nm")
        s = rd.read_spc(spc_bytes([spec(1)], AX[0], AX[-1], float_y=False), "b.spc")
        np.testing.assert_allclose(s.X[0], spec(1), atol=1e-6)
        s = rd.read_spc(spc_bytes([spec(0), spec(1), spec(2)], AX[0], AX[-1], multi=True), "c.spc")
        self.assertEqual(s.X.shape, (3, 141))

    def test_opus(self):
        wn = np.linspace(9000, 4000, 200)
        y = 0.5 + 0.1 * np.sin(wn / 300)
        def param(key, typ, val):
            raw = struct.pack("<i", val) if typ == 0 else struct.pack("<d", val) if typ == 1 else (val.encode() + b"\0").ljust(4, b"\0")
            raw = raw.ljust((len(raw) + 1) // 2 * 2, b"\0")
            return key.encode().ljust(4, b"\0") + struct.pack("<hh", typ, len(raw) // 2) + raw
        params = param("DPF", 0, 1) + param("NPT", 0, 200) + param("FXV", 1, 9000.0) + param("LXV", 1, 4000.0) + \
            param("CSF", 1, 1.0) + param("DXU", 2, "WN") + b"END\0" + b"\0" * 4
        data = y.astype("<f4").tobytes()
        buf = bytearray(b"\x0a\x0a\xfe\xfe" + b"\0" * 500)
        poff, doff = 504, 504 + len(params)
        struct.pack_into("<BBBBii", buf, 24, 31, 0, 0, 0, len(params) // 4, poff)
        struct.pack_into("<BBBBii", buf, 36, 15, 0, 0, 0, len(data) // 4, doff)
        blob = bytes(buf) + params + data
        d = tempfile.mkdtemp()
        open(os.path.join(d, "sample.0"), "wb").write(blob)
        s = rd.read(os.path.join(d, "sample.0"))
        np.testing.assert_allclose(s.X[0], y, rtol=1e-6)
        np.testing.assert_allclose(s.axis, wn)
        self.assertEqual(s.unit, "cm-1")

    def test_spa_asd_procspec_mat(self):
        n = 300
        y = np.linspace(0.1, 0.9, n)
        buf = bytearray(2000 + 4 * n)
        buf[30:40] = b"My sample\0"
        struct.pack_into("<i", buf, 564, n)
        struct.pack_into("<ff", buf, 576, 10000.0, 4000.0)
        struct.pack_into("<HI", buf, 304 + 32, 3, 2000)
        buf[2000:2000 + 4 * n] = y.astype("<f4").tobytes()
        s = rd.read_spa(bytes(buf), "x.spa")
        np.testing.assert_allclose(s.X[0], y, rtol=1e-6)
        self.assertEqual(s.names, ["My sample"])

        a = bytearray(484 + 8 * 2151)
        a[:3] = b"as7"
        a[186] = 1
        struct.pack_into("<ff", a, 191, 350.0, 1.0)
        a[199] = 2
        struct.pack_into("<H", a, 204, 2151)
        r = np.linspace(0.2, 0.6, 2151)
        a[484:] = r.astype("<f8").tobytes()
        s = rd.read_asd(bytes(a), "f.asd")
        np.testing.assert_allclose(s.X[0], r)
        self.assertEqual(s.axis[-1], 2500.0)

        xml = ("<OOIProcessedSpectrum><channelWavelengths>" + "".join(f"<double>{v}</double>" for v in AX) +
               "</channelWavelengths><processedPixels>" + "".join(f"<double>{v}</double>" for v in spec(0)) +
               "</processedPixels></OOIProcessedSpectrum>")
        zb = io.BytesIO()
        with zipfile.ZipFile(zb, "w") as z:
            z.writestr("ps_0.xml", xml)
        s = rd.read_procspec(zb.getvalue(), "o.procspec")
        np.testing.assert_allclose(s.X[0], spec(0))

        from scipy.io import savemat
        mb = io.BytesIO()
        savemat(mb, {"spectra": np.vstack([spec(0), spec(1)]).T, "wavelength": AX})
        s = rd.read_mat(mb.getvalue(), "m.mat")
        self.assertEqual(s.X.shape, (2, 141))
        np.testing.assert_allclose(s.axis, AX)


class BundleTest(unittest.TestCase):
    def test_zip_folder_combine_references_resample(self):
        d = tempfile.mkdtemp()
        zpath = os.path.join(d, "batch.zip")
        with zipfile.ZipFile(zpath, "w") as z:
            for k in range(3):
                z.writestr(f"run/S{k}.spc", spc_bytes([spec(k)], AX[0], AX[-1]))
            ax2 = np.linspace(990, 1710, 200)          # another instrument grid
            y2 = np.interp(ax2, AX, spec(1))
            z.writestr("run/S9.csv", "nm,abs\n" + "\n".join(f"{a},{b}" for a, b in zip(ax2, y2)))
            z.writestr("../evil.spc", spc_bytes([spec(0)], AX[0], AX[-1]))     # path traversal: skipped
            z.writestr("notes.docx", b"ignored")
        refs = pd.DataFrame({"Sample": ["S0", "S1", "S2", "S9"], "Moisture": [1.1, 2.2, 3.3, 9.9]})
        s = rd.read(zpath, references=refs)
        self.assertEqual(s.n, 4)
        self.assertEqual(sorted(s.meta["Moisture"]), [1.1, 2.2, 3.3, 9.9])
        np.testing.assert_allclose(s.X[3], spec(1), atol=1e-3)   # linear interpolation twice
        with self.assertRaisesRegex(rd.ReadError, "extrapolate"):
            rd.resample(s.X, s.axis, np.linspace(900, 1700, 50))
        wn = rd.to_unit(AX, "nm", "cm-1")
        back = rd.resample(s.X[:1], wn, AX, unit="cm-1", target_unit="nm")
        np.testing.assert_allclose(back[0], s.X[0], atol=1e-9)

    def test_closed_format_message(self):
        d = tempfile.mkdtemp()
        open(os.path.join(d, "a.nir"), "wb").write(b"\0" * 100)
        with self.assertRaisesRegex(rd.ReadError, "CSV or JCAMP-DX"):
            rd.read(os.path.join(d, "a.nir"))


if __name__ == "__main__":
    unittest.main()
