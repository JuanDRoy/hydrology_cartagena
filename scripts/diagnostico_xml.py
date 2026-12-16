"""Muestra la estructura real de BOA_ADD_OFFSET y Spectral_Information."""
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
xml_path = next((ROOT / "data" / "raw" / "metadatos").glob("*.xml"))
print("XML:", xml_path)

tree = ET.parse(xml_path)
root = tree.getroot()

def local(tag):
    return tag.split("}", 1)[1] if "}" in tag else tag

print("\n--- BOA_QUANTIFICATION_VALUE ---")
for el in root.iter():
    if local(el.tag) == "BOA_QUANTIFICATION_VALUE" and el.text:
        print(" ", el.text.strip())
        break

print("\n--- BOA_ADD_OFFSET ---")
for el in root.iter():
    if local(el.tag) == "BOA_ADD_OFFSET":
        print(" ", el.attrib, "->", el.text.strip() if el.text else None)

print("\n--- Spectral_Information ---")
for el in root.iter():
    if local(el.tag) == "Spectral_Information":
        print(" ", el.attrib)
        # hijos directos, por si hay algo interesante
        for child in el:
            print("      child:", local(child.tag), "=", (child.text or "").strip()[:40])