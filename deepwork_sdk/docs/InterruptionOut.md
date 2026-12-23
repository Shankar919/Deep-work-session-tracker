# InterruptionOut


## Properties

Name | Type | Description | Notes
------------ | ------------- | ------------- | -------------
**id** | **int** |  | 
**reason** | **str** |  | 
**pause_time** | **datetime** |  | 
**resumed_at** | **datetime** |  | 

## Example

```python
from openapi_client.models.interruption_out import InterruptionOut

# TODO update the JSON string below
json = "{}"
# create an instance of InterruptionOut from a JSON string
interruption_out_instance = InterruptionOut.from_json(json)
# print the JSON string representation of the object
print(InterruptionOut.to_json())

# convert the object into a dict
interruption_out_dict = interruption_out_instance.to_dict()
# create an instance of InterruptionOut from a dict
interruption_out_from_dict = InterruptionOut.from_dict(interruption_out_dict)
```
[[Back to Model list]](../README.md#documentation-for-models) [[Back to API list]](../README.md#documentation-for-api-endpoints) [[Back to README]](../README.md)


