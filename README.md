### Service Status Monitor
A python script that watches the status of OpenAI and other configurable services and notify in case of any incidents or outages. Implemented by leveraging RSS feed from providers.
```
pip install -r requirements.txt
python script.py
```

### Configuration File
Configuration is read from config.yaml; The script will auto create a basic one for OpenAI status checks. Additional providers can be configured by modifying config.yaml

Sample:

```
interval: 10
providers:
  - name: OpenAI
    url: https://status.openai.com/feed.rss
```
