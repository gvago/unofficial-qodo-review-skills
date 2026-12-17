public inherited sharing class FieldAccess {
    public static Boolean canUpdate(String objectName, String fieldName) {
        Schema.SObjectType objectType = Schema.getGlobalDescribe().get(objectName);
        if (objectType == null) {
            return false;
        }
        Schema.SObjectField field = objectType.getDescribe().fields.getMap().get(fieldName);
        return field != null && field.getDescribe().isUpdateable();
    }
}
