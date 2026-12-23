# HistoryItem


## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**id** | **int** |  | 
**title** | **str** |  | 
**goal** | **str** |  | 
**scheduled_duration** | **int** |  | 
**status** | [**SessionStatus**](SessionStatus.md) |  | 
**created_at** | **str** |  | 
**start_time** | **str** |  | 
**end_time** | **str** |  | 
**interruptions** | [**List[InterruptionResponse]**](InterruptionResponse.md) |  | 
**focused_seconds** | **int** |  | 
**paused_seconds** | **int** |  | 
**pause_count** | **int** |  | 
**focus_snapshot_at** | **datetime** |  | 

## Example

```python
from deepwork_sdk.models.history_item import HistoryItem

# TODO update the JSON string below
json = "{}"
# create an instance of HistoryItem from a JSON string
history_item_instance = HistoryItem.from_json(json)
# print the JSON string representation of the object
print(HistoryItem.to_json())

# convert the object into a dict
history_item_dict = history_item_instance.to_dict()
# create an instance of HistoryItem from a dict
history_item_from_dict = HistoryItem.from_dict(history_item_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


