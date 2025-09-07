import json
import pandas as pd
import numpy as np
import difflib

def parse_tabbed_hierarchy_leaves(filepath):
    """
    Reads a file with tab-indented lines and returns ONLY the dotted paths
    that correspond to leaf nodes (i.e., no deeper children).
    """
    with open(filepath, 'r', encoding='utf-8') as f:
        lines = [line.rstrip('\n') for line in f]

    # We'll store (indent_level, dotted_path) for each line
    parsed_lines = []

    def get_indent_level(line):
        """
        Counts leading tabs. If your file uses spaces, adapt accordingly.
        """
        indent = 0
        while indent < len(line) and line[indent] == '\t':
            indent += 1
        return indent

    stack = []
    for line in lines:
        indent_level = get_indent_level(line)
        label = line[indent_level:].strip()
        if not label:  # Skip empty lines
            continue

        # Pop until the top of the stack has a smaller indent (meaning it's the parent)
        while stack and stack[-1][0] >= indent_level:
            stack.pop()

        if stack:
            parent_path = stack[-1][1]
            new_path = parent_path + '.' + label
        else:
            new_path = label

        parsed_lines.append((indent_level, new_path))
        stack.append((indent_level, new_path))

    # Determine which lines are leaves by comparing indent with the next line
    leaves = []
    for i, (curr_indent, curr_path) in enumerate(parsed_lines):
        if i == len(parsed_lines) - 1:
            # Last line is always a leaf
            leaves.append(curr_path)
        else:
            next_indent, _ = parsed_lines[i + 1]
            # If next line indent <= current, no deeper child => leaf
            if next_indent <= curr_indent:
                leaves.append(curr_path)

    return leaves

def create_fixture_for_subject(input_file):
    """
    1. Parses the 'anthro.txt' file.
    2. Finds leaf paths.
    3. Writes a JSON fixture file 'anthro.json' for a Django model
       named 'myapp.MeasurementDefinition'.
       Each leaf becomes:
         {
           "model": "myapp.measurementdefinition",
           "pk": <int>,
           "fields": {"code": <path>, "name": <path>}
         }
    """

    df = pd.read_excel(input_file,index_col=0)

    ix = list(df.index)
    byear = df['BIRTH_YEAR-ANSUR88']

    fixture_data = []
    pk_counter = 1

    for subj in ix:
            
        fixture_entry = {
            "model": "core.subject",
            "pk": pk_counter,
            "fields": {
                "user": None,
                "anonymized_at": None,
                "birth_date": '19'+str(byear[subj])+"-01-01"
                }
            }
        fixture_data.append(fixture_entry)
        pk_counter += 1

    # Write to output_file in JSON format
    with open('subject.json', 'w', encoding='utf-8') as f:
        json.dump(fixture_data, f, indent=2)

    print("Fixture created")
    
    return(fixture_data)

if __name__ == "__main__":
    # Just run the fixture creation with hard-coded input/output.
    
    subjects = create_fixture_for_subject('ansur.xlsx')
