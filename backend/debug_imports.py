import importlib
import pkgutil
import inspect
from pathlib import Path
from src.plugins.plugin_base import PluginBase

print("Discovering plugins...")
plugins_dir = Path("src/plugins")
print(f"Plugin directory: {plugins_dir}")

for finder, modname, ispkg in pkgutil.walk_packages(
    path=[str(plugins_dir)],
    prefix="src.plugins."
):
    print(f"Found module: {modname}, is_package: {ispkg}")
    
    try:
        module = importlib.import_module(modname)
        print(f"  Imported module: {modname}")
        
        for attr_name in dir(module):
            attr = getattr(module, attr_name)
            if (isinstance(attr, type) and 
                issubclass(attr, PluginBase) and 
                attr is not PluginBase):
                
                print(f"  Found plugin class: {attr.__name__}")
                print(f"    Has input: {hasattr(attr, 'input')}")
                if hasattr(attr, 'input'):
                    print(f"    input: {attr.input}")
                print(f"    Has InputModel: {hasattr(attr, 'InputModel')}")
                if hasattr(attr, 'InputModel'):
                    print(f"    InputModel: {attr.InputModel}")
                print(f"    Has requirements: {hasattr(attr, 'requirements')}")
                if hasattr(attr, 'requirements'):
                    print(f"    requirements: {attr.requirements}")
                    
    except ImportError as e:
        print(f"  Error importing {modname}: {e}")
    except Exception as e:
        print(f"  Error processing {modname}: {e}")
        
# Specifically check AudioTranscribePlugin
print("\nSpecifically checking AudioTranscribePlugin...")
try:
    from src.plugins.transform.audio_transcribe.plugin import AudioTranscribePlugin as ATP1
    print(f"Imported from plugin.py: {ATP1.__name__}")
    print(f"  Has input: {hasattr(ATP1, 'input')}")
    if hasattr(ATP1, 'input'):
        print(f"  input: {ATP1.input}")
    print(f"  Has requirements: {hasattr(ATP1, 'requirements')}")
    if hasattr(ATP1, 'requirements'):
        print(f"  requirements: {ATP1.requirements}")
except Exception as e:
    print(f"Error importing from plugin.py: {e}")
    
try:
    from src.plugins.transform.audio_transcribe import AudioTranscribePlugin as ATP2
    print(f"Imported from audio_transcribe: {ATP2.__name__}")
    print(f"  Has input: {hasattr(ATP2, 'input')}")
    if hasattr(ATP2, 'input'):
        print(f"  input: {ATP2.input}")
    print(f"  Has requirements: {hasattr(ATP2, 'requirements')}")
    if hasattr(ATP2, 'requirements'):
        print(f"  requirements: {ATP2.requirements}")
except Exception as e:
    print(f"Error importing from audio_transcribe: {e}")
    
print("\nComparing the two imports:")
try:
    from src.plugins.transform.audio_transcribe.plugin import AudioTranscribePlugin as ATP1
    from src.plugins.transform.audio_transcribe import AudioTranscribePlugin as ATP2
    print(f"ATP1 is ATP2: {ATP1 is ATP2}")
    print(f"ATP1 == ATP2: {ATP1 == ATP2}")
except Exception as e:
    print(f"Error comparing imports: {e}")

# Check audio_transcribe.py vs audio_transcribe/
print("\nComparing audio_transcribe.py vs audio_transcribe/:")
import pkgutil
for finder, name, ispkg in pkgutil.iter_modules(["src/plugins/transform"]):
    print(f"Found in transform: {name}, is_package: {ispkg}") 