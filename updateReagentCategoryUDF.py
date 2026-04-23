#!/usr/bin/env python3
import argparse
import sys
from urllib.parse import urlparse
import xml.etree.ElementTree as ET
from xml.dom.minidom import parseString
import glsapiutil3


def setup_arguments():
    parser = argparse.ArgumentParser()
    parser.add_argument('-u', '--username', required=True)
    parser.add_argument('-p', '--password', required=True)
    parser.add_argument('-s', '--stepURI', required=True)
    parser.add_argument('-f', '--fieldName', required=True)
    return parser.parse_args()


def get_reagent_category(clarity, stepURI):
    response = clarity.GET(f'{stepURI}/reagents')
    xml_str = response.decode('utf-8') if isinstance(response, bytes) else response
    root = ET.fromstring(xml_str)

    reagent_category_elem = root.find('reagent-category')
    if reagent_category_elem is None:
        raise ValueError("No <reagent-category> element found in reagents response")
    return reagent_category_elem.text


def update_reagent_udf(clarity, category, stepURI, fieldName):
    detailsURI = f'{stepURI}/details'
    print(f'Details URI: {detailsURI}')

    detailsGET = clarity.GET(detailsURI)
    step_dom = parseString(detailsGET)

    fields_nodes = step_dom.getElementsByTagName('fields')
    if not fields_nodes:
        print("ERROR: No <fields> section found in step details")
        return False

    fields_section = fields_nodes[0]

    new_field = step_dom.createElement('udf:field')
    new_field.setAttribute('name', fieldName)
    new_field.setAttribute('type', 'String')
    text_node = step_dom.createTextNode(str(category))
    new_field.appendChild(text_node)
    fields_section.appendChild(new_field)

    newXML = step_dom.toxml().encode('utf-8')
    clarity.PUT(newXML, detailsURI)
    return True


def main():
    args = setup_arguments()

    parsed = urlparse(args.stepURI)
    base_uri = f'{parsed.scheme}://{parsed.netloc}'

    clarity = glsapiutil3.glsapiutil3()
    clarity.setHostname(base_uri)
    clarity.setup(args.username, args.password)

    try:
        print('Getting reagent category...')
        category = get_reagent_category(clarity, args.stepURI)
        print(f'Reagent category: {category}')
        update_reagent_udf(clarity, category, args.stepURI, args.fieldName)
        print('Done.')
    except Exception as e:
        print(f'Something went wrong: {e}')
        sys.exit(1)


if __name__ == '__main__':
    main()
