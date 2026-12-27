from common import *
import time,subprocess
def main():
    while not (OUT/'model/last-driver.json').is_file():
        time.sleep(3)
    assert read(OUT/'model/last-driver.json')['all_shards']
    assert (OUT/'private/independent-layouts.json').is_file()
    for script in ['resource.py','aggregate.py']:
        subprocess.run([sys.executable,'-B',str(OUT/'src'/script)],check=True)
if __name__=='__main__':main()
