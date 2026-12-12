import { ReactNode, createContext, useContext, useEffect, useMemo, useState } from "react";
import { SortPayload } from "react-admin";

type FilterValues = Record<string, any> | undefined;

type FilterValuesContextValue = {
    entity: string | undefined;
    filterValues: FilterValues;
    sort: SortPayload | undefined;
    setEntity: (entity: string | undefined) => void;
    setFilterValues: (filterValues: FilterValues) => void;
    setSort: (sort: SortPayload | undefined) => void;
};

// The entity tells which list published, see REPORT_ENTITY_* in reports/functions
// The export menu is rendered outside of the tab that holds the list with the filters
const FilterValuesContext = createContext<FilterValuesContextValue>({
    entity: undefined,
    filterValues: undefined,
    sort: undefined,
    setEntity: () => undefined,
    setFilterValues: () => undefined,
    setSort: () => undefined,
});

type FilterValuesProviderProps = {
    children: ReactNode;
};

export const FilterValuesProvider = ({ children }: FilterValuesProviderProps) => {
    const [entity, setEntity] = useState<string | undefined>(undefined);
    const [filterValues, setFilterValues] = useState<FilterValues>(undefined);
    const [sort, setSort] = useState<SortPayload | undefined>(undefined);

    const value = useMemo(
        () => ({ entity, filterValues, sort, setEntity, setFilterValues, setSort }),
        [entity, filterValues, sort]
    );

    return <FilterValuesContext.Provider value={value}>{children}</FilterValuesContext.Provider>;
};

export const useFilterValues = () => {
    const { entity, filterValues, sort } = useContext(FilterValuesContext);
    return { entity, filterValues, sort };
};

export const usePublishFilterValues = (
    entity: string,
    filterValues: FilterValues,
    sort: SortPayload | undefined,
    enabled = true
) => {
    const { setEntity, setFilterValues, setSort } = useContext(FilterValuesContext);

    useEffect(() => {
        if (!enabled) {
            return;
        }
        setEntity(entity);
        setFilterValues(filterValues);
        setSort(sort);
        return () => {
            setEntity(undefined);
            setFilterValues(undefined);
            setSort(undefined);
        };
    }, [entity, filterValues, sort, enabled, setEntity, setFilterValues, setSort]);
};
