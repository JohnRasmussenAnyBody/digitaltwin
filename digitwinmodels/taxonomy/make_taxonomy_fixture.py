import pickle
import json
import pandas as pd
import numpy as np
import difflib
import re

"""
Read the taxonomy file with tab-indented lines and return ONLY the dotted paths
that correspond to leaf nodes (i.e., no deeper children) along with their
aliases that are separated by double-slashes, //
Ignores anything after the # character on each line as a comment.
The function returns the two lists leaves and aliases, which should
have the same length.
"""
def parse_tabbed_hierarchy_leaves(filepath):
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
        # Remove anything after the # character
        line = line.split('#', 1)[0].rstrip()

        if not line.strip():  # Skip empty or comment-only lines
            continue

        indent_level = get_indent_level(line)
        label = line[indent_level:].strip()
        if not label:  # Skip empty labels after comment removal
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
    aliases = []
    for i, (curr_indent, curr_path) in enumerate(parsed_lines):
        if i == len(parsed_lines) - 1:
            
            # Last line is always a leaf
            plist = curr_path.split('//')
            if len(plist) > 1:
                aliases.append(curr_path.split('//', 1)[-1])
            else:
                aliases.append('')                
            leaves.append(plist[0])
        else:
            next_indent, _ = parsed_lines[i + 1]
            # If next line indent <= current, no deeper child => leaf
            if next_indent <= curr_indent:
                plist = curr_path.split('//')
                if len(plist) > 1:
                    aliases.append(curr_path.split('//', 1)[-1])
                else:
                    aliases.append('')                
                leaves.append(plist[0])

    return leaves, aliases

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
def create_fixture_for_measurementdefinitions(matches, itable, output_file):

    leaves = list(matches.index)

    fixture_data = []
    pk_counter = 1

    for leaf in leaves:
        
        aliases = matches.loc[leaf,'aliases'].split('//')
            
        fixture_entry = {
            "model": "soldiers.taxonomy",
            "pk": pk_counter,
            "fields": {
                "code": leaf,
                "aliases": aliases
            }
        }
        fixture_data.append(fixture_entry)
        pk_counter += 1

    # Write to output_file in JSON format
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(fixture_data, f, indent=2)

    print(f"Fixture created: {output_file}")
    
    return(fixture_data)

# Help function to add aliases to the mmatches table
def add_alias(matches,leaf,alias):
    if alias in matches.loc[leaf,'aliases']:
        return
    if matches.loc[leaf,'aliases']:
        matches.loc[leaf,'aliases'] += '//'
    matches.loc[leaf,'aliases'] += alias
    return    

def make_label_table3(flist,leaves,aliases):
    
    matches = pd.DataFrame(index=leaves, columns=['aliases','vector'], dtype=str)
    matches['aliases'] = aliases
    
    # Process the files
    for fname in flist:
        df = pd.read_excel(fname,index_col=0)
        cols = list(df.columns)

        # Loop for ansur processing.
        if 'ansur' in fname:
            for col in cols:
                colsplit=col.lower().split('.')
                for leaf in leaves:
                    leafsplit=leaf.lower().split('.')
                    
                    # This takes care of original ANSUR properties
                    if 'ANSUR' in leaf:
                        if col.split('.')[-1] == leaf.split('.')[-1]:
                            add_alias(matches,leaf,col)
                            break
                    
                    # This takes care of processed AMS properties included in the ANSUR file
                    else:
                        if len(leafsplit) < 3 or len(colsplit) < 3:
                            continue
                        if colsplit[-2] == leafsplit[-2] and colsplit[-1] == leafsplit[-1]:
                            if leafsplit[-3] in ['right','left']:
                                if leafsplit[-3] == colsplit[-3]:
                                    add_alias(matches,leaf,col)
                                    break
                            else:
                                add_alias(matches,leaf,col)
                                break

        # Check whether we can expect to find Fourier labels
        # If so the columns must contain an angular frequency
        if 'omega' in cols:
            pattern = r"_([ab])(\d{1,3})$"
            for leaf in leaves:
                if 'omega' in leaf:
                    matches.loc[leaf,'aliases'] = 'omega'
                    break
            
            # For each column, check if it is a Fourier coefficient,
            # prune the coefficient off the dof name, and add the dof
            # to the set of dofs
            dofset = set()
            for col in cols:
                last = col.split('.')[-1]
                match = re.search(pattern, last)
                if match:
                    dofset.add(re.sub(pattern, '', col))
                 
            # Convert to a sorted list and and figure out the coefficient 
            # order
            doflist = sorted(dofset)
            doflen = np.zeros((len(doflist),),dtype=int)

            # Find the highest coefficient number for each dof                
            for i,dof in enumerate(doflist):
                dofl = len(dof)
                maxcoef = 0
                for col in cols:
                    if dof == col[:dofl]:
                        last = col.split('.')[-1]
                        match = re.search(pattern, last)
                        coef = int(match.group(2))
                        maxcoef = max(coef,maxcoef)
                doflen[i] = maxcoef

                # Locate the taxonomy position of alias dof and update matches                
                try:
                    index = aliases.index(dof)
                    leaf = leaves[index]
                    add_alias(matches,leaf,dof)
                    matches.loc[leaf,'vector'] = '__Fourier__'+str(doflen[i])
                except:
                    pass
  
    # Create inverse table. We need this to map data from matrices to
    # taxonomy leaves.
    itable = {}
    alist = list(matches['aliases'])
    for i,alias in enumerate(alist):
        if not alias:
            continue
        
        # Look out for multiple aliases for the same taxonomy leaf
        if '//' in alias:
            aliaslist = alias.split('//')
            for aliasitem in aliaslist:
                itable[aliasitem] = matches.index[i]
        else:
            itable[alias] = matches.index[i]

    return matches, itable

if __name__ == "__main__":
    # Just run the fixture creation with hard-coded input/output.
    taxonomy_file = "taxonomy.txt"
    output_file = "taxonomy.json"
    inputs = ['ansur.xlsx','CosSinFixedRelevant.xlsx']

    leaves,aliases = parse_tabbed_hierarchy_leaves(taxonomy_file)    
    matches, itable = make_label_table3(inputs,leaves,aliases)
    matches.to_excel('matches.xlsx')
    with open("itable.pcl", "wb") as f:
        pickle.dump(itable, f)
    
    fixdata = create_fixture_for_measurementdefinitions(matches, itable, output_file)
