"""The sentences that are misread as they are written, what stays as it is, that doing it twice changes nothing, and how long a long text
takes."""

import random
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
from spanish_figures import readable


@pytest.mark.parametrize("text, said", [
    # Sentences whose figures were heard wrong as they are written.
    ("El precio del crédito en primera matrícula es de 21,50 €, y el total del curso asciende a 1.290 €.",
     "El precio del crédito en primera matrícula es de veintiún euros y 50 céntimos, y el total del curso asciende a 1290 euros."),
    ("La ciudad tiene 56.789 habitantes, 1.234 comercios y un presupuesto de 212,7 millones de euros.",
     "La ciudad tiene 56789 habitantes, 1234 comercios y un presupuesto de 212 coma 7 millones de euros."),
    ("La tasa de aprobados subió del 68,4 % al 73 %, es decir, 4,6 puntos más que el año pasado.",
     "La tasa de aprobados subió del 68 coma 4 % al 73 %, es decir, 4 coma 6 puntos más que el año pasado."),
    ("Es la 3.ª convocatoria del XXV Congreso, que se celebra en el 2.º piso del edificio I.",
     "Es la tercera convocatoria del XXV Congreso, que se celebra en el segundo piso del edificio I."),
    ("Puedes llamar al 912 345 678 o escribir a info@example.org de lunes a viernes.",
     "Puedes llamar al 9 1 2, 3 4 5, 6 7 8 o escribir a info@example.org de lunes a viernes."),
    ("La nota final es 0,4 × examen + 0,6 × prácticas, y hace falta al menos un 5 en cada parte.",
     "La nota final es 0 coma 4 por examen más 0 coma 6 por prácticas, y hace falta al menos un 5 en cada parte."),
    ("El servidor tiene 128 GB de memoria, consume 450 W y alcanza 3,2 GHz.",
     "El servidor tiene 128 gigas de memoria, consume 450 W y alcanza 3 coma 2 gigahercios."),
    ("¿Has visto que el Erasmus+ de 2027 da 350 €/mes en Italia y 450 € en Noruega? ¡Increíble!",
     "¿Has visto que el Erasmus+ de 2027 da 350 euros al mes en Italia y 450 euros en Noruega? ¡Increíble!"),
    ("La defensa será a las 9:30 en el aula 2.14, y la revisión, a las 16:45.",
     "La defensa será a las 9 y 30 en el aula 2.14, y la revisión, a las 16 y 45."),
    # Thousands and hours.
    ("2.000.000 de personas", "2000000 de personas"), ("1.290-1.500 €", "1290 a 1500 euros"), ("de 9:00 a 14:00 h", "de 9 a 14 horas"),
    ("9:30-10:05", "9 y 30 a 10 y 5"), ("a la 1:00", "a la una en punto"), ("a la 1:30 y a las 21:15", "a la una y 30 y a las veintiuna y 15"),
    ("a las 10:00 de la mañana", "a las 10 de la mañana"), ("de 1:00 a 9:00", "de una a 9 horas"), ("09:05", "9 y 5"),
    # Dates.
    ("El 15/10/2026, no el 05-03-2027.", "El 15 de octubre de 2026, no el 5 de marzo de 2027."), ("(1/9/2026)", "(1 de septiembre de 2026)"),
    ("del 1/9/2026 al 31/12/2026", "del 1 de septiembre de 2026 al 31 de diciembre de 2026"),
    # Decimals, negatives and ranges.
    ("7,05 y 0,125", "7 coma 05 y 0 coma 125"), ("1.234,56 (2,5).", "1234 coma 56 (2 coma 5)."), ("68,4%", "68 coma 4%"),
    ("3,5, 4,5 y 5", "3 coma 5, 4 coma 5 y 5"), ("-2,5 °C", "menos 2 coma 5 °C"), ("un 8,5/10", "un 8 coma 5/10"),
    ("2,5–3,5 %", "2 coma 5 a 3 coma 5 %"), ("2,50-3,50 €", "2 coma 50 a 3 euros y 50 céntimos"),
    # Money.
    ("1 €", "un euro"), ("1,50 €", "un euro y 50 céntimos"), ("2,5 €", "2 euros y 50 céntimos"), ("12,50 €", "12 euros y 50 céntimos"),
    ("0,05 €", "5 céntimos"), ("0,01 €", "un céntimo"), ("31,41 €", "treinta y un euros y cuarenta y un céntimos"),
    ("91 € y 11 €", "noventa y un euros y 11 euros"), ("21,50 euros", "veintiún euros y 50 céntimos"), ("121 €", "121 euros"), ("450€", "450 euros"), ("0,50 €", "50 céntimos"), ("30,00 €", "30 euros"),
    ("-21,50 €", "menos veintiún euros y 50 céntimos"), ("2.000.000 €", "2000000 de euros"), ("312,7 M€", "312 coma 7 millones de euros"),
    ("1 M€", "un millón de euros"),
    ("1,5 millones de €", "1 coma 5 millones de euros"), ("0,125 €/kWh", "0 coma 125 euros por kilovatio hora"),
    ("21,50 €/crédito", "veintiún euros y 50 céntimos por crédito"), ("en €/mes", "en euros al mes"),
    # Units, ordinals and telephone numbers.
    ("1 GB a 80 km/h", "1 giga a 80 kilómetros por hora"), ("3,2GHz", "3 coma 2 gigahercios"), ("10×15 cm", "10 por 15 cm"),
    ("1.er curso, 3ª y 10.º", "primer curso, tercera y décimo"),
    ("91 234 56 78", "9 1, 2 3 4, 5 6, 7 8"), ("+34 600 12 34 56", "+34 6 0 0, 1 2, 3 4, 5 6"),
])
def test_what_the_engine_misreads_is_rewritten(text, said):
    assert readable(text) == said and readable(said) == said


@pytest.mark.parametrize("text", [
    # Read well.
    "El centro publica hoy en su web el calendario de exámenes del curso 2026-2027.",
    "El TFG y el TFM se depositan en la sede electrónica antes del 30 de junio.",
    "Para la beca del MEC necesitas el NIE o el DNI, el IBAN de tu cuenta y el certificado del SEPE.",
    "El plazo empieza el 1 de septiembre de 2026 y termina el 15/10.",
    "Del siglo XVII al XXI, la Universidad ha cambiado más que en los quince siglos anteriores.",
    "Según el art. 12.3 del RD 123/2020, el Sr. Director y la Dra. García firmarán el acta, etc.",
    "73 %", "450 euros", "450 W",
    # May be something else.
    "la 3.11.2", "192.168.1.1", "192.168.100.200", "0.125", "escala 1:50", "16:9", "10:30:15", "2026-27", "3.14", "1,234,567", "1,2,3", "A2,5", "v3,2", "007,5", "2,5x", "0,4/0,6", "COVID-2,5",
    "10/25/2026", "32/10/2026", "15/10-2026", "5/15/10/2026", "15/10/2026/3", "15-10-2026-2", "15/10/26", "2026-10-15",
    "https://example.org/a?n=2,5&m=3.ª", "a.2,5@example.org", "www.example.org/21,50", "art. 149.1.1.ª", "n.º 5", "un 4,5-3,2",
    "ES91 2100 0418 4502 0005 1332", "912345678", "912 345 678 123", "912 345 000 €", "1920x1080", "25.º", "",
])
def test_what_is_read_well_or_may_be_something_else_stays(text):
    assert readable(text) == text


def test_twice_is_the_same_as_once():
    """The marking proxy does it again over what an executor sent."""
    pieces = ["1", "2", "21", "0", "2026", "/10/", "912", "345", "000", "00", "500", "1.000", ",", ".", "/", " ", "-", "–", "€", "%", "km/h", "GHz", "m",
              "mes", "º", "ª", "er", "×", "+34", " + ", "(", "a", "de", "euros", "con", "h", "\u00a0", ":", "M€", "millones", "tel. ", "10:30", ":00", "las "]
    dice = random.Random(27)
    for _ in range(30_000):
        text = "".join(dice.choices(pieces, k=dice.randint(2, 11)))
        said = readable(text)
        assert readable(said) == said, text


@pytest.mark.parametrize("piece", [
    "La tasa subió del 68,4 % al 73 %, 21,50 €/mes. ", "1/", "1/1/2026", "1-1-2026-", "1", "1,", "1.000.", " ", "123 ", "912 345 ", "€/", "€/a", "×", "a", "1-", "1,5-",
    "1,5/", "a@ ", "\u00a0", "3.ª"])
def test_a_long_text_takes_a_moment(piece):
    """200,000 characters, the longest text of a speech, whatever they are: less than a second, and never by the square."""
    text = (piece * 200_000)[:200_000]
    started = time.process_time()
    readable(text)
    assert time.process_time() - started < 5
