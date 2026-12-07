MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]


def fecha_larga(f):
    """07 de septiembre del 2011"""
    return f"{f.day:02d} de {MESES[f.month - 1]} del {f.year}"


def rango_fechas(ini, fin=None):
    """Texto del periodo: 'entre el 06 y 07 de septiembre del 2011'."""
    if not ini:
        return ""
    if not fin or fin == ini:
        return f"el {fecha_larga(ini)}"
    if (ini.year, ini.month) == (fin.year, fin.month):
        return f"entre el {ini.day:02d} y {fin.day:02d} de {MESES[ini.month - 1]} del {ini.year}"
    if ini.year == fin.year:
        return (f"entre el {ini.day:02d} de {MESES[ini.month - 1]} "
                f"y el {fin.day:02d} de {MESES[fin.month - 1]} del {ini.year}")
    return f"entre el {fecha_larga(ini)} y el {fecha_larga(fin)}"