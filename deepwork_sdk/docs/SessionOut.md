# SessionOut


## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**id** | **int** |  | 
**title** | **str** |  | 
**goal** | **str** |  | 
**scheduled_duration** | **int** |  | 
**status** | **str** |  | 
**created_at** | **datetime** |  | 
**start_time** | **datetime** |  | 
**end_time** | **datetime** |  | 
**interruptions** | [**List[InterruptionOut]**](InterruptionOut.md) |  | 

## Example

```python
from openapi_client.models.session_out import SessionOut

# TODO update the JSON string below
json = "{}"
# create an instance of SessionOut from a JSON string
session_out_instance = SessionOut.from_json(json)
# print the JSON string representation of the object
print(SessionOut.to_json())

# convert the object into a dict
session_out_dict = session_out_instance.to_dict()
# create an instance of SessionOut from a dict
session_out_from_dict = SessionOut.from_dict(session_out_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


