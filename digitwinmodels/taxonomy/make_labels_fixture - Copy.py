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

def create_fixture_for_measurementdefinitions(input_file, output_file):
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
    # Read pre-created table of ammr positions for each label
    df = pd.read_excel('matches.xlsx', header=None)
    
    # Create a dictionary mapping values from first column to second column
    matches = dict(zip(df.iloc[:, 1], df.iloc[:, 0]))

    leaves = parse_tabbed_hierarchy_leaves(input_file)
    fixture_data = []
    pk_counter = 1

    for leaf in leaves:
        try:
            mtch = matches[leaf]
        except:
            mtch = None
            
        fixture_entry = {
            "model": "myapp.labels",
            "pk": pk_counter,
            "fields": {
                "code": leaf,
                "name": leaf,
                "ammr": mtch
            }
        }
        fixture_data.append(fixture_entry)
        pk_counter += 1

    # Write to output_file in JSON format
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(fixture_data, f, indent=2)

    print(f"Fixture created: {output_file}")
    
    return(fixture_data)

# This function reads a matrix of data and tries to match its headers with
# the label tree definitions. The process is not error proof, and the
# result has to be manually checked.
def make_label_table(labels):
    labs = []
    for label in labels:
        labs.append(label['fields']['name'])
    
    # Process ANSUR data
    ansur = pd.read_excel('ansur.xlsx',index_col=0)

    cols = ansur.columns
    closest_matches = {}
    for col in cols:
        matches = difflib.get_close_matches(col, labs, n=1, cutoff=0.2)  # n=1 returns top match
        closest_matches[col] = matches[0] if matches else None
    
    pd.Series(closest_matches).to_excel('matches.xlsx')
    return

if __name__ == "__main__":
    # Just run the fixture creation with hard-coded input/output.
    input_file = "anthro.txt"
    output_file = "anthro.json"
    
    labels = create_fixture_for_measurementdefinitions(input_file, output_file)
