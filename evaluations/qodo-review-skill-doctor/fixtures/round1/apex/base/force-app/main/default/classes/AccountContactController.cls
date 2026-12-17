public with sharing class AccountContactController {
    @AuraEnabled(cacheable=true)
    public static Contact getPrimaryContact(Id accountId) {
        return ContactSelector.selectPrimaryForAccount(accountId);
    }
}
