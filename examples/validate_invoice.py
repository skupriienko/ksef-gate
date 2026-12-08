"""Validate a sample KSeF 2.0 FA(3) XML invoice and build/verify its Offline24 QR URL."""

from __future__ import annotations

from ksef_gate import (
    KsefEnvironment,
    build_offline24_qr,
    validate_fa3_xml,
    validate_nip,
    verify_offline24_qr,
)

SAMPLE_FA3_XML = """<?xml version="1.0" encoding="UTF-8"?>
<Faktura xmlns="http://crd.gov.pl/wzor/2025/06/25/13775/">
  <Naglowek>
    <KodFormularza kodSystemowy="FA (3)" wersjaSchemy="1-0E">FA</KodFormularza>
    <WariantFormularza>3</WariantFormularza>
    <DataWytworzeniaFa>2026-04-15T10:30:00Z</DataWytworzeniaFa>
  </Naglowek>
  <Podmiot1>
    <DaneIdentyfikacyjne>
      <NIP>5260250995</NIP>
      <Nazwa>Acme Polska Sp. z o.o.</Nazwa>
    </DaneIdentyfikacyjne>
    <Adres>
      <KodKraju>PL</KodKraju>
      <AdresL1>ul. Marszalkowska 100, 00-001 Warszawa</AdresL1>
    </Adres>
  </Podmiot1>
  <Podmiot2>
    <DaneIdentyfikacyjne>
      <NIP>7010001453</NIP>
      <Nazwa>Beta Klient S.A.</Nazwa>
    </DaneIdentyfikacyjne>
    <JST>2</JST>
    <GV>2</GV>
  </Podmiot2>
  <Fa>
    <KodWaluty>PLN</KodWaluty>
    <P_1>2026-04-15</P_1>
    <P_2>FV/2026/04/001</P_2>
    <P_13_1>1000.00</P_13_1>
    <P_14_1>230.00</P_14_1>
    <P_15>1230.00</P_15>
    <Adnotacje>
      <P_16>2</P_16>
      <P_17>2</P_17>
      <P_18>2</P_18>
      <P_18A>2</P_18A>
    </Adnotacje>
    <RodzajFaktury>VAT</RodzajFaktury>
    <FaWiersz>
      <NrWierszaFa>1</NrWierszaFa>
      <P_7>Cloud Compliance Gate License</P_7>
      <P_8A>szt</P_8A>
      <P_8B>2</P_8B>
      <P_9A>500.00</P_9A>
      <P_11>1000.00</P_11>
      <P_12>23</P_12>
    </FaWiersz>
  </Fa>
</Faktura>
"""


def main() -> None:
    nip_res = validate_nip("5260250995")
    print(f"NIP check: valid={nip_res.valid}, normalized={nip_res.normalized_nip}")

    qr = build_offline24_qr(SAMPLE_FA3_XML, env=KsefEnvironment.PROD)
    print(f"Offline24 QR: {qr.url}")

    report = validate_fa3_xml(
        SAMPLE_FA3_XML,
        strict=True,
        offline24_qr_url=qr.url,
        env=KsefEnvironment.PROD,
    )
    print(f"FA(3) valid={report.valid}, errors={report.error_count}, warnings={report.warning_count}")

    verify_res = verify_offline24_qr(qr.url, SAMPLE_FA3_XML)
    print(f"QR verify: valid={verify_res.valid}")


if __name__ == "__main__":
    main()
